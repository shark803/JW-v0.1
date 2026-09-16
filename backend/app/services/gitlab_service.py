"""GitLab 客户端服务：用平台设置中（加密存储）的令牌真实调用 GitLab API。

负责：解析 repoUrl → 项目、连接测试、读分支、创建 Merge Request。
令牌解密只在服务内部进行，不外泄。
"""

from __future__ import annotations

import base64
from urllib.parse import quote, urlparse, urlunparse

import httpx

from app.core.security import decrypt_secret
from app.repositories import Repositories


class GitLabError(Exception):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


async def _config(repos: Repositories) -> tuple[str, str]:
    """返回 (base_url, token)。未配置时抛 GitLabError。"""
    cp = (await repos.settings.get()).code_platform
    if cp.platform != "gitlab":
        raise GitLabError("当前代码平台连接器不是 GitLab", status_code=400)
    token = decrypt_secret(cp.token)
    if not cp.base_url or not token:
        raise GitLabError("GitLab 未配置 base_url 或访问令牌", status_code=400)
    return cp.base_url.rstrip("/"), token


def project_path_from_repo(repo_url: str) -> str:
    """从 repoUrl 解析出 GitLab 项目路径（namespace/project）。

    支持 http(s)://host/ns/proj.git 与 git@host:ns/proj.git。
    """
    url = repo_url.strip()
    if url.startswith(("http://", "https://")):
        path = urlparse(url).path
    elif "@" in url and ":" in url:
        path = url.split(":", 1)[1]
    else:
        path = url
    return path.strip("/").removesuffix(".git")


async def clone_info(repos: Repositories, repo_url: str) -> dict:
    """用配置的 GitLab（base_url + 解密令牌）生成本地可用的 HTTP 克隆地址。

    以**配置的代码平台 base_url** 为权威主机（repoUrl 的 host 可能是占位如 git.local），
    路径取自 repoUrl；令牌以 oauth2:<token> 注入。返回含明文令牌的 cloneUrl（供开发者本地克隆）。
    """
    base, token = await _config(repos)
    path = project_path_from_repo(repo_url)
    parts = urlparse(base)
    netloc = f"oauth2:{token}@{parts.hostname}" + (f":{parts.port}" if parts.port else "")
    clone_url = urlunparse(parts._replace(netloc=netloc, path=f"/{path}.git"))
    return {"path": path, "clone_url": clone_url, "base_url": base}


async def _request(base: str, token: str, method: str, path: str, **kw: object) -> httpx.Response:
    # follow_redirects：GitLab 项目改名/转移后旧路径会 301 到新路径，需跟随（否则读项目 301 报错）
    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
        resp = await client.request(
            method, f"{base}/api/v4{path}", headers={"PRIVATE-TOKEN": token}, **kw
        )
    return resp


async def test_connection(repos: Repositories) -> dict:
    """连接测试：返回 GitLab 版本与当前用户。"""
    base, token = await _config(repos)
    try:
        ver = await _request(base, token, "GET", "/version")
        me = await _request(base, token, "GET", "/user")
    except httpx.HTTPError as e:
        raise GitLabError(f"无法连接 GitLab：{e}") from e
    if ver.status_code == 401 or me.status_code == 401:
        raise GitLabError("GitLab 令牌无效或已过期", status_code=401)
    if ver.status_code != 200:
        raise GitLabError(f"GitLab 返回异常：HTTP {ver.status_code}")
    return {
        "ok": True,
        "baseUrl": base,
        "version": ver.json().get("version"),
        "user": me.json().get("username"),
    }


async def _project_id(base: str, token: str, repo_url: str) -> str:
    path = project_path_from_repo(repo_url)
    resp = await _request(base, token, "GET", f"/projects/{quote(path, safe='')}")
    if resp.status_code == 404:
        raise GitLabError(f"GitLab 中未找到项目：{path}", status_code=404)
    if resp.status_code != 200:
        raise GitLabError(f"读取项目失败：HTTP {resp.status_code}")
    return str(resp.json()["id"])


_ACCESS_LEVELS = {50: "Owner", 40: "Maintainer", 30: "Developer", 20: "Reporter", 10: "Guest"}


async def list_projects(repos: Repositories, search: str = "", limit: int = 20) -> list[dict]:
    """列出配置的 GitLab 中当前令牌可见的仓库（供新建项目选择）。"""
    base, token = await _config(repos)
    params = {
        "membership": "true",
        "per_page": str(min(max(limit, 1), 100)),
        "order_by": "last_activity_at",
        "simple": "false",
    }
    if search:
        params["search"] = search
    try:
        resp = await _request(base, token, "GET", "/projects", params=params)
    except httpx.HTTPError as e:
        raise GitLabError(f"无法连接 GitLab：{e}") from e
    if resp.status_code == 401:
        raise GitLabError("GitLab 令牌无效或已过期", status_code=401)
    if resp.status_code != 200:
        raise GitLabError(f"读取仓库列表失败：HTTP {resp.status_code}")
    out = []
    for p in resp.json():
        ns = p.get("path_with_namespace", "")
        access = (p.get("permissions", {}) or {}).get("project_access") or {}
        level = access.get("access_level") if isinstance(access, dict) else None
        out.append({
            "name": p.get("path", p.get("name", "")),
            "namespace": ns.rsplit("/", 1)[0] if "/" in ns else "",
            "pathWithNamespace": ns,
            "defaultBranch": p.get("default_branch") or "main",
            "httpUrl": p.get("http_url_to_repo", ""),
            "visibility": p.get("visibility", ""),
            "permission": _ACCESS_LEVELS.get(level, "成员" if level else "可见"),
        })
    return out


async def list_branches(repos: Repositories, repo_url: str) -> list[dict]:
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)
    resp = await _request(base, token, "GET", f"/projects/{pid}/repository/branches")
    if resp.status_code != 200:
        raise GitLabError(f"读取分支失败：HTTP {resp.status_code}")
    return [
        {"name": b["name"], "default": b["default"], "commit": b["commit"]["short_id"]}
        for b in resp.json()
    ]


async def list_commits(repos: Repositories, repo_url: str, ref: str = "", limit: int = 20) -> list[dict]:
    """列出仓库提交（含从 VSCode/任何客户端推上来的），按分支/引用过滤。"""
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)
    params: dict[str, str] = {"per_page": str(min(max(limit, 1), 100))}
    if ref:
        params["ref_name"] = ref
    resp = await _request(base, token, "GET", f"/projects/{pid}/repository/commits", params=params)
    if resp.status_code == 404:
        raise GitLabError(f"分支不存在或无提交：{ref}", status_code=404)
    if resp.status_code != 200:
        raise GitLabError(f"读取提交失败：HTTP {resp.status_code}")
    return [
        {
            "id": c.get("short_id", ""),
            "title": c.get("title", ""),
            "author": c.get("author_name", ""),
            "authored_at": c.get("authored_date", ""),
            "web_url": c.get("web_url", ""),
        }
        for c in resp.json()
    ]


async def commits_for_task(
    repos: Repositories, repo_url: str, task_id: str, scan: int = 200
) -> list[dict]:
    """扫描仓库**全部分支**的近期提交（all=true），筛出消息含 task_id 的提交（约定 `JW-Task: <id>`）。

    覆盖 VSCode/任意客户端在任意分支上的提交；按时间倒序、去重。
    """
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)
    out: dict[str, dict] = {}
    per_page = 100
    pages = max(1, min(scan // per_page, 5))  # 最多扫 5 页（500 条），防大仓库拖慢
    for page in range(1, pages + 1):
        resp = await _request(
            base, token, "GET", f"/projects/{pid}/repository/commits",
            params={"all": "true", "per_page": str(per_page), "page": str(page)},
        )
        if resp.status_code != 200:
            break
        rows = resp.json()
        for c in rows:
            if task_id in (c.get("message", "") or "") and c.get("short_id") not in out:
                out[c["short_id"]] = {
                    "id": c.get("short_id", ""),
                    "title": c.get("title", ""),
                    "author": c.get("author_name", ""),
                    "authored_at": c.get("authored_date", ""),
                    "web_url": c.get("web_url", ""),
                    "branch": "",
                }
        if len(rows) < per_page:
            break
    return sorted(out.values(), key=lambda x: x["authored_at"], reverse=True)


async def commit_branches(repos: Repositories, repo_url: str, sha: str) -> list[str]:
    """返回包含某提交的分支名列表（用于从 tagged 提交推导 work 分支）。"""
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)
    resp = await _request(
        base, token, "GET", f"/projects/{pid}/repository/commits/{quote(sha, safe='')}/refs",
        params={"type": "branch"},
    )
    if resp.status_code != 200:
        return []
    return [r["name"] for r in resp.json() if r.get("type") == "branch"]


async def get_merge_request_by_branch(
    repos: Repositories, repo_url: str, source_branch: str
) -> dict:
    """按源分支查最新 MR（不限状态）。返回 exists/iid/state/web_url/title/target_branch/merge_status。"""
    if not source_branch:
        return {"exists": False}
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)
    resp = await _request(
        base, token, "GET", f"/projects/{pid}/merge_requests",
        params={"source_branch": source_branch, "order_by": "updated_at", "per_page": "1"},
    )
    if resp.status_code != 200:
        raise GitLabError(f"读取 MR 失败：HTTP {resp.status_code}")
    items = resp.json()
    if not items:
        return {"exists": False}
    mr = items[0]
    return {
        "exists": True,
        "iid": mr.get("iid"),
        "state": mr.get("state", ""),  # opened | merged | closed
        "web_url": mr.get("web_url", ""),
        "title": mr.get("title", ""),
        "source_branch": mr.get("source_branch", ""),
        "target_branch": mr.get("target_branch", ""),
        "merge_status": mr.get("detailed_merge_status") or mr.get("merge_status"),
    }


async def get_mr_approvals(repos: Repositories, repo_url: str, iid: int) -> str | None:
    """返回 MR 审批进度字符串（如 "2/2"）；接口不可用则 None。"""
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)
    resp = await _request(base, token, "GET", f"/projects/{pid}/merge_requests/{iid}/approvals")
    if resp.status_code != 200:
        return None
    d = resp.json()
    required = d.get("approvals_required")
    got = len(d.get("approved_by", []) or [])
    if required is None:
        return f"{got} 人已批" if got else None
    return f"{got}/{required}"


async def latest_pipeline(repos: Repositories, repo_url: str, ref: str) -> dict | None:
    """返回某 ref 的最新流水线 {status, web_url, id}；无则 None。"""
    if not ref:
        return None
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)
    resp = await _request(
        base, token, "GET", f"/projects/{pid}/pipelines",
        params={"ref": ref, "per_page": "1", "order_by": "id", "sort": "desc"},
    )
    if resp.status_code != 200 or not resp.json():
        return None
    p = resp.json()[0]
    return {"status": p.get("status"), "web_url": p.get("web_url"), "id": p.get("id")}


async def compare(repos: Repositories, repo_url: str, from_ref: str, to_ref: str) -> dict:
    """比较 from_ref..to_ref：返回 {commits: [...], diffs: [{old_path,new_path,new_file,deleted_file,diff}]}。

    ahead = to_ref 相对 from_ref 领先的提交数（commits 长度）。
    """
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)
    resp = await _request(
        base, token, "GET", f"/projects/{pid}/repository/compare",
        params={"from": from_ref, "to": to_ref},
    )
    if resp.status_code != 200:
        raise GitLabError(f"分支比较失败：HTTP {resp.status_code}")
    d = resp.json()
    return {"commits": d.get("commits", []) or [], "diffs": d.get("diffs", []) or []}


_MAX_FILE_BYTES = 512 * 1024  # 超过则不返回内容（避免把大文件塞进浏览器）


async def get_tree(repos: Repositories, repo_url: str, ref: str, path: str = "") -> list[dict]:
    """列出某目录下的条目（懒加载，不递归）。返回 [{type, name, path}]。"""
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)
    params = {"ref": ref, "path": path, "per_page": "100"}
    resp = await _request(base, token, "GET", f"/projects/{pid}/repository/tree", params=params)
    if resp.status_code != 200:
        raise GitLabError(f"读取目录失败：HTTP {resp.status_code}")
    nodes = [{"type": n["type"], "name": n["name"], "path": n["path"]} for n in resp.json()]
    # 目录在前、同类按名排序
    nodes.sort(key=lambda n: (n["type"] != "tree", n["name"].lower()))
    return nodes


async def get_file(repos: Repositories, repo_url: str, ref: str, path: str) -> dict:
    """读取文件内容（文本）。二进制/超大文件返回 editable=False 且不含 content。"""
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)
    fp = quote(path, safe="")
    resp = await _request(base, token, "GET", f"/projects/{pid}/repository/files/{fp}", params={"ref": ref})
    if resp.status_code == 404:
        raise GitLabError(f"文件不存在：{path}", status_code=404)
    if resp.status_code != 200:
        raise GitLabError(f"读取文件失败：HTTP {resp.status_code}")
    data = resp.json()
    size = int(data.get("size", 0) or 0)
    raw = base64.b64decode(data.get("content", "")) if data.get("encoding") == "base64" else b""
    try:
        text = raw.decode("utf-8")
        editable = size <= _MAX_FILE_BYTES
    except UnicodeDecodeError:
        text, editable = "", False  # 二进制
    return {
        "path": path,
        "ref": ref,
        "size": size,
        "content": text if editable else "",
        "editable": editable,
        "blob_id": data.get("blob_id", ""),
    }


async def commit_file(
    repos: Repositories,
    repo_url: str,
    *,
    branch: str,
    base_branch: str,
    path: str,
    content: str,
    message: str,
) -> dict:
    """把单文件改动提交到 branch（不存在则从 base_branch 建）。仅允许 ai/ 前缀分支。"""
    if not branch.startswith("ai/"):
        raise GitLabError("仅允许提交到 ai/ 前缀的临时分支（保护分支只读）", status_code=400)
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)
    body: dict = {
        "branch": branch,
        "commit_message": message or f"chore: edit {path} via 精卫工作台",
        "actions": [{"action": "update", "file_path": path, "content": content}],
    }
    # 目标分支不存在时以 base_branch 为起点创建
    br = await _request(base, token, "GET", f"/projects/{pid}/repository/branches/{quote(branch, safe='')}")
    if br.status_code == 404:
        body["start_branch"] = base_branch
    resp = await _request(base, token, "POST", f"/projects/{pid}/repository/commits", json=body)
    if resp.status_code not in (200, 201):
        raise GitLabError(f"提交失败：HTTP {resp.status_code} {resp.text[:160]}")
    c = resp.json()
    return {"id": c.get("short_id", c.get("id", "")), "webUrl": c.get("web_url", ""), "branch": branch}


async def create_merge_request(
    repos: Repositories,
    repo_url: str,
    *,
    source_branch: str,    target_branch: str,
    title: str,
    description: str = "",
) -> dict:
    """在 GitLab 创建 MR；源分支不存在时先从目标分支创建。返回 web_url 等。"""
    base, token = await _config(repos)
    pid = await _project_id(base, token, repo_url)

    # 确保源分支存在
    br = await _request(
        base, token, "GET", f"/projects/{pid}/repository/branches/{quote(source_branch, safe='')}"
    )
    if br.status_code == 404:
        created = await _request(
            base,
            token,
            "POST",
            f"/projects/{pid}/repository/branches",
            params={"branch": source_branch, "ref": target_branch},
        )
        if created.status_code not in (200, 201):
            raise GitLabError(f"创建源分支失败：HTTP {created.status_code}")

    resp = await _request(
        base,
        token,
        "POST",
        f"/projects/{pid}/merge_requests",
        json={
            "source_branch": source_branch,
            "target_branch": target_branch,
            "title": title,
            "description": description,
        },
    )
    if resp.status_code == 409:
        # 已存在同源→目标的 MR：返回既有的
        existing = await _request(
            base,
            token,
            "GET",
            f"/projects/{pid}/merge_requests",
            params={"source_branch": source_branch, "target_branch": target_branch, "state": "opened"},
        )
        items = existing.json() if existing.status_code == 200 else []
        if items:
            mr = items[0]
            return {"iid": mr["iid"], "webUrl": mr["web_url"], "title": mr["title"], "existed": True}
        raise GitLabError("MR 已存在但无法读取", status_code=409)
    if resp.status_code not in (200, 201):
        raise GitLabError(f"创建 MR 失败：HTTP {resp.status_code} {resp.text[:120]}")
    mr = resp.json()
    return {"iid": mr["iid"], "webUrl": mr["web_url"], "title": mr["title"], "existed": False}
