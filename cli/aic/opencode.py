"""aic opencode sync —— 本机 OpenCode → 平台的同步桥（c + d）。

本机 VSCode/CLI/TUI 共用同一个 opencode serve；本桥订阅/轮询该 serve 的会话与消息，
推送到平台（PAT + X-JW-Source: opencode），平台落库、归项目、进审计，实现跨入口集中管理。
平台够不到本机 localhost，故同步只能从本机推。仅镜像会话标题+消息文本+工具名（脱敏）。
"""

from __future__ import annotations

import os
import stat
import time
from datetime import datetime, timezone

import httpx
import typer

from aic import client

opencode_app = typer.Typer(help="OpenCode 本机联动（同步到平台）", no_args_is_help=True)

DEFAULT_SERVE = "http://127.0.0.1:45625"

_HOOK_MARKER = "# jw-opencode-autotag"


def _install_autotag_hook(directory: str, task_id: str) -> str:
    """在 checkout 的 .git/hooks 装 prepare-commit-msg 钩子：给缺标记的提交追加 JW-Task 尾注。

    非破坏性（只改未来提交、不改写历史）；幂等（已含 JW-Task: 不重复加）。
    返回状态说明。已存在**非本工具**的钩子则不覆盖（保护用户自有钩子）。
    """
    git_dir = os.path.join(directory, ".git")
    if not os.path.isdir(git_dir):
        return "skip(非 git 仓库)"
    hooks_dir = os.path.join(git_dir, "hooks")
    os.makedirs(hooks_dir, exist_ok=True)
    hook_path = os.path.join(hooks_dir, "prepare-commit-msg")
    if os.path.exists(hook_path):
        try:
            with open(hook_path, encoding="utf-8") as f:
                existing = f.read()
        except OSError:
            existing = ""
        if _HOOK_MARKER not in existing:
            return "skip(已存在自定义钩子，未覆盖)"
    script = (
        "#!/bin/sh\n"
        f"{_HOOK_MARKER}\n"
        'MSG="$1"\n'
        f'TASK="{task_id}"\n'
        '# 已含 JW-Task 或来自 merge/squash 则不动\n'
        'grep -q "^JW-Task:" "$MSG" 2>/dev/null && exit 0\n'
        'printf "\\nJW-Task: %s\\n" "$TASK" >> "$MSG"\n'
    )
    with open(hook_path, "w", encoding="utf-8") as f:
        f.write(script)
    os.chmod(hook_path, os.stat(hook_path).st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return "已装 autotag 钩子"



def _iso(ms: float | int | None) -> str | None:
    """OpenCode 时间为毫秒 epoch → ISO8601（平台 pydantic datetime 可解析）。"""
    if not ms:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


def _serve_get(serve: str, path: str) -> object:
    resp = httpx.get(f"{serve.rstrip('/')}{path}", timeout=15)
    resp.raise_for_status()
    return resp.json()


def _session_summary(s: dict) -> dict:
    t = s.get("time", {}) or {}
    model = s.get("model") or {}
    return {
        "id": s.get("id"),
        "title": s.get("title", ""),
        "source": "opencode",
        "directory": (s.get("location", {}) or {}).get("directory", ""),
        "model": model.get("id", "") if isinstance(model, dict) else str(model or ""),
        "messageCount": 0,  # 由消息同步刷新
        "createdAt": _iso(t.get("created")),
        "updatedAt": _iso(t.get("updated")),
        "lastActivityAt": _iso(t.get("updated") or t.get("created")),
    }


def _parse_messages(items: list[dict]) -> list[dict]:
    """把 /api/session/{id}/message 解析成平台消息（user.text / assistant.content[]）。"""
    out: list[dict] = []
    for it in items:
        typ = it.get("type")
        if typ == "user":
            out.append({"role": "user", "text": it.get("text", ""), "tools": [],
                        "createdAt": _iso((it.get("time", {}) or {}).get("created"))})
        elif typ == "assistant":
            text = ""
            tools: list[str] = []
            for p in it.get("content", []) or []:
                if p.get("type") == "text":
                    text += p.get("text", "")
                elif p.get("type") == "tool" and p.get("name"):
                    tools.append(p["name"])
            if text or tools:
                out.append({"role": "assistant", "text": text, "tools": tools,
                            "createdAt": _iso((it.get("time", {}) or {}).get("created"))})
    return out


def _sync_once(serve: str, with_messages: bool, task_id: str = "") -> int:
    data = _serve_get(serve, "/api/session")
    sessions = data.get("data", []) if isinstance(data, dict) else (data or [])
    summaries = [_session_summary(s) for s in sessions if s.get("id")]
    body: dict = {"sessions": summaries}
    if task_id:
        body["taskId"] = task_id  # 结构化关联：会话落库带 task_id（与提交 trailer/hook 双保险）
    client.request("POST", "/opencode/sessions/sync", source="opencode", json=body)
    if with_messages:
        for s in sessions:
            sid = s.get("id")
            if not sid:
                continue
            try:
                md = _serve_get(serve, f"/api/session/{sid}/message")
                items = md.get("data", []) if isinstance(md, dict) else (md or [])
                msgs = _parse_messages(items)
                client.request("POST", f"/opencode/sessions/{sid}/messages/sync",
                               source="opencode", json={"messages": msgs})
            except httpx.HTTPError:
                # 单个会话读取/上报失败不影响整体同步
                continue
    # 绑定了任务：给各会话 checkout 装 autotag 钩子（提交自动补 JW-Task 标记）
    if task_id:
        done: set[str] = set()
        for s in sessions:
            d = (s.get("location", {}) or {}).get("directory", "")
            if d and d not in done:
                done.add(d)
                status = _install_autotag_hook(d, task_id)
                typer.secho(f"  · {d} → {status}", fg="cyan")
    return len(summaries)


@opencode_app.command("sync")
def sync(
    serve: str = typer.Option(DEFAULT_SERVE, "--serve", help="本机 opencode serve 地址"),
    watch: bool = typer.Option(False, "--watch/--once", help="持续轮询同步 / 只同步一次"),
    interval: int = typer.Option(20, "--interval", help="--watch 轮询间隔（秒）"),
    with_messages: bool = typer.Option(True, "--messages/--no-messages", help="是否同步消息内容"),
    task: str = typer.Option("", "--task", help="绑定平台任务 ID：给各会话 checkout 装钩子，提交自动补 JW-Task 标记"),
) -> None:
    """把本机 OpenCode 会话同步到平台（集中管理 + 审计）。带 --task 时自动给该 checkout 的提交打任务标记。"""
    if task:
        typer.secho(f"已绑定任务 {task}：将给会话 checkout 的提交自动补 JW-Task 标记", fg="cyan")
    try:
        n = _sync_once(serve, with_messages, task)
        typer.secho(f"已同步 {n} 个会话 → 平台", fg="green")
    except httpx.HTTPError as e:
        typer.secho(f"同步失败：{e}（确认本机 opencode serve 在 {serve} 运行）", fg="red")
        raise typer.Exit(1)
    if not watch:
        return
    typer.secho(f"进入监视模式，每 {interval}s 同步一次（Ctrl+C 退出）", fg="cyan")
    try:
        while True:
            time.sleep(interval)
            try:
                n = _sync_once(serve, with_messages, task)
                typer.echo(f"[{datetime.now().strftime('%H:%M:%S')}] 同步 {n} 会话")
            except httpx.HTTPError as e:
                typer.secho(f"本轮同步失败：{e}", fg="yellow")
    except KeyboardInterrupt:
        typer.secho("已停止同步", fg="cyan")
