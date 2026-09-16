from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.core.http import upstream_error
from app.core.ids import new_id
from app.core.permissions import require_roles
from app.core.presets import default_skill_ids
from app.core.security import Principal, current_principal, resolve_source
from app.repositories import get_repositories
from app.schemas.audit import RiskLevel
from app.schemas.project import Project, ProjectCloneInfo, ProjectCreate, ProjectUpdate
from app.schemas.repo import RepoCommit, RepoCommitRequest, RepoCommitResult, RepoFile, RepoNode
from app.schemas.user import Role
from app.services import audit_service, gitlab_service
from app.services.gitlab_service import GitLabError

router = APIRouter()


@router.get("", response_model=list[Project], summary="项目列表")
async def list_projects() -> list[Project]:
    return await get_repositories().projects.list()


@router.post(
    "",
    response_model=Project,
    status_code=status.HTTP_201_CREATED,
    summary="新建项目",
    dependencies=[Depends(require_roles(Role.project_admin))],
)
async def create_project(payload: ProjectCreate) -> Project:
    """新建项目向导提交入口（PRD §6.3）。一仓一项目：同一 GitLab 仓库不可重复绑定。"""
    repos = get_repositories()
    now = datetime.now(timezone.utc)
    # 一仓一项目守卫：按 GitLab 仓库路径去重（namespace/proj），已绑定则拒绝
    new_path = gitlab_service.project_path_from_repo(payload.repo_url).lower()
    if new_path:
        for p in await repos.projects.list():
            if gitlab_service.project_path_from_repo(p.repo_url).lower() == new_path:
                raise HTTPException(
                    status_code=409,
                    detail=f"该 GitLab 仓库已被项目「{p.name}」({p.id}) 绑定，一个仓库只允许一个项目",
                )
    # 名对齐：未填名则取 GitLab 仓库名
    name = payload.name.strip() or (new_path.split("/")[-1] if new_path else "")
    # 未显式指定 Skills 时，按所选技术栈预置一套最佳实践（用户可在项目配置页增删）
    skill_ids = payload.skill_ids or default_skill_ids(payload.language)
    project = Project(
        id=new_id("proj"),
        name=name,
        repoUrl=payload.repo_url,
        defaultBranch=payload.default_branch,
        owner=payload.owner,
        team=payload.team,
        status=payload.enable_mode,
        skillIds=skill_ids,
        createdAt=now,
    )
    return await repos.projects.add(project)


@router.get("/{project_id}", response_model=Project, summary="项目详情")
async def get_project(project_id: str) -> Project:
    project = await get_repositories().projects.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")
    return project


@router.put(
    "/{project_id}",
    response_model=Project,
    summary="更新项目配置",
    dependencies=[Depends(require_roles(Role.project_admin))],
)
async def update_project(project_id: str, payload: ProjectUpdate) -> Project:
    """更新项目配置（PRD §6.4）。仅覆盖显式传入的字段。"""
    repos = get_repositories()
    project = await repos.projects.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")
    changes = payload.model_dump(exclude_unset=True, by_alias=False)
    for field, value in changes.items():
        setattr(project, field, value)
    return await repos.projects.update(project)


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除项目",
    dependencies=[Depends(require_roles(Role.project_admin))],
)
async def delete_project(project_id: str) -> None:
    """删除平台项目（仅解除平台侧登记，不动 GitLab 仓库）。"""
    repos = get_repositories()
    if await repos.projects.get(project_id) is None:
        raise HTTPException(status_code=404, detail="project not found")
    await repos.projects.delete(project_id)


@router.get("/{project_id}/branches", summary="读取项目分支（真实调用 GitLab）")
async def project_branches(project_id: str) -> list[dict]:
    repos = get_repositories()
    project = await repos.projects.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")
    try:
        return await gitlab_service.list_branches(repos, project.repo_url)
    except GitLabError as e:
        raise upstream_error(e.status_code, e.message) from e


@router.get(
    "/{project_id}/clone-info",
    response_model=ProjectCloneInfo,
    summary="获取本地克隆信息（含令牌的 HTTP 克隆地址）",
    dependencies=[Depends(require_roles(Role.developer, Role.project_admin, Role.reviewer))],
)
async def project_clone_info(
    project_id: str,
    principal: Principal = Depends(current_principal),
    x_jw_source: str | None = Header(default=None, alias="X-JW-Source"),
) -> ProjectCloneInfo:
    """用平台配置的 GitLab（base_url + 加密令牌）生成本地可直接 git clone 的地址（供 VSCode/OpenCode 用）。"""
    repos = get_repositories()
    project = await repos.projects.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")
    try:
        info = await gitlab_service.clone_info(repos, project.repo_url)
    except GitLabError as e:
        raise upstream_error(e.status_code, e.message) from e

    await audit_service.record(
        repos,
        source=resolve_source("web", x_jw_source),
        user=principal.user,
        project=project.name,
        event_type="生成克隆凭据",
        risk=RiskLevel.high,
        detail=f"{info['path']} @ {info['base_url']}",
    )
    return ProjectCloneInfo(
        project_id=project.id,
        project_name=project.name,
        path=info["path"],
        default_branch=project.default_branch,
        clone_url=info["clone_url"],
        base_url=info["base_url"],
    )


_repo_read = [Depends(require_roles(Role.developer, Role.project_admin, Role.reviewer))]


async def _project_or_404(project_id: str):
    project = await get_repositories().projects.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")
    return project


@router.get("/{project_id}/repo/tree", response_model=list[RepoNode], summary="仓库目录树（懒加载）", dependencies=_repo_read)
async def repo_tree(project_id: str, ref: str = "main", path: str = "") -> list[RepoNode]:
    project = await _project_or_404(project_id)
    try:
        nodes = await gitlab_service.get_tree(get_repositories(), project.repo_url, ref, path)
    except GitLabError as e:
        raise upstream_error(e.status_code, e.message) from e
    return [RepoNode(**n) for n in nodes]


@router.get("/{project_id}/repo/file", response_model=RepoFile, summary="读取仓库文件内容", dependencies=_repo_read)
async def repo_file(project_id: str, path: str, ref: str = "main") -> RepoFile:
    project = await _project_or_404(project_id)
    try:
        data = await gitlab_service.get_file(get_repositories(), project.repo_url, ref, path)
    except GitLabError as e:
        raise upstream_error(e.status_code, e.message) from e
    return RepoFile(**data)


@router.get("/{project_id}/repo/commits", response_model=list[RepoCommit], summary="仓库提交记录（含 VSCode 提交）", dependencies=_repo_read)
async def repo_commits(project_id: str, ref: str = "", limit: int = 20) -> list[RepoCommit]:
    project = await _project_or_404(project_id)
    try:
        commits = await gitlab_service.list_commits(get_repositories(), project.repo_url, ref, limit)
    except GitLabError as e:
        raise upstream_error(e.status_code, e.message) from e
    return [RepoCommit(**c) for c in commits]


@router.post("/{project_id}/repo/commit", response_model=RepoCommitResult, summary="在线编辑提交（仅 ai/ 分支）", dependencies=_repo_read)
async def repo_commit(
    project_id: str,
    payload: RepoCommitRequest,
    principal: Principal = Depends(current_principal),
    x_jw_source: str | None = Header(default=None, alias="X-JW-Source"),
) -> RepoCommitResult:
    """把单文件改动提交到 ai/* 临时分支（保护分支只读），并写审计。"""
    project = await _project_or_404(project_id)
    branch = payload.branch or f"ai/edit-{principal.user}"
    try:
        result = await gitlab_service.commit_file(
            get_repositories(),
            project.repo_url,
            branch=branch,
            base_branch=payload.base_branch,
            path=payload.path,
            content=payload.content,
            message=payload.message,
        )
    except GitLabError as e:
        raise upstream_error(e.status_code, e.message) from e

    await audit_service.record(
        get_repositories(),
        source=resolve_source("web", x_jw_source),
        user=principal.user,
        project=project.name,
        event_type="在线编辑提交",
        risk=RiskLevel.high,
        detail=f"{payload.path} → {branch}（{result['id']}）",
    )
    return RepoCommitResult(id=result["id"], web_url=result["webUrl"], branch=result["branch"])
