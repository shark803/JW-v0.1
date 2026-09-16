"""aic pi sync —— 本机 Pi 会话 → 平台的同步桥。

Pi 无 HTTP serve，会话以 JSONL 落盘于 `~/.pi/agent/sessions/<cwd>/<ts>_<uuid>.jsonl`（每行一个 typed 事件：
session / model_change / message …）。本桥解析这些文件，推送到平台（复用 opencode 会话镜像端点，`source=pi`），
平台落库、按目录归项目、进审计，实现 pi 会话的集中管理。`--task` 复用 autotag 钩子给该 checkout 的提交补 JW-Task。
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime

import httpx
import typer

from aic import client
from aic.opencode import _install_autotag_hook  # 复用 autotag 钩子（agent 无关）

pi_app = typer.Typer(help="Pi 本机联动（会话同步到平台）", no_args_is_help=True)

DEFAULT_SESSIONS_DIR = os.path.expanduser("~/.pi/agent/sessions")


def _parse_session(path: str) -> dict | None:
    """解析一个 pi 会话 JSONL 文件 → 平台会话摘要 + 消息。无 session 头则跳过。"""
    sid = ""
    cwd = ""
    created = ""
    updated = ""
    model = ""
    title = ""
    msgs: list[dict] = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except json.JSONDecodeError:
                    continue
                typ = o.get("type")
                ts = o.get("timestamp") or ""
                if ts:
                    updated = ts
                    created = created or ts
                if typ == "session":
                    sid = o.get("id", "")
                    cwd = o.get("cwd", "")
                    created = o.get("timestamp") or created
                elif typ == "model_change":
                    model = o.get("modelId") or model
                elif typ == "message":
                    m = o.get("message", {}) or {}
                    role = m.get("role")
                    if role not in ("user", "assistant"):
                        continue
                    text = "".join(
                        p.get("text", "") for p in (m.get("content") or []) if p.get("type") == "text"
                    )
                    msgs.append({"role": role, "text": text, "tools": [], "createdAt": ts})
                    if role == "user" and not title and text.strip():
                        title = text.strip()[:48]
    except OSError:
        return None
    if not sid:
        return None
    return {
        "summary": {
            "id": sid,
            "title": title or sid,
            "source": "pi",
            "directory": cwd,
            "model": model,
            "messageCount": len(msgs),
            "createdAt": created or None,
            "updatedAt": updated or None,
            "lastActivityAt": updated or None,
        },
        "messages": msgs,
    }


def _session_files(sessions_dir: str) -> list[str]:
    out: list[str] = []
    for root, _dirs, files in os.walk(sessions_dir):
        out += [os.path.join(root, fn) for fn in files if fn.endswith(".jsonl")]
    return out


def _sync_once(sessions_dir: str, with_messages: bool, task_id: str = "") -> int:
    parsed = [p for p in (_parse_session(f) for f in _session_files(sessions_dir)) if p]
    if not parsed:
        return 0
    summaries = [p["summary"] for p in parsed]
    body: dict = {"sessions": summaries}
    if task_id:
        body["taskId"] = task_id  # 结构化关联：会话落库带 task_id（与提交 trailer/hook 双保险）
    client.request("POST", "/opencode/sessions/sync", source="pi", json=body)
    if with_messages:
        for p in parsed:
            sid = p["summary"]["id"]
            try:
                client.request(
                    "POST", f"/opencode/sessions/{sid}/messages/sync",
                    source="pi", json={"messages": p["messages"]},
                )
            except httpx.HTTPError:
                continue
    if task_id:
        done: set[str] = set()
        for p in parsed:
            d = p["summary"]["directory"]
            if d and d not in done:
                done.add(d)
                typer.secho(f"  · {d} → {_install_autotag_hook(d, task_id)}", fg="cyan")
    return len(summaries)


@pi_app.command("sync")
def sync(
    sessions_dir: str = typer.Option(DEFAULT_SESSIONS_DIR, "--sessions-dir", help="pi 会话目录"),
    watch: bool = typer.Option(False, "--watch/--once", help="持续轮询同步 / 只同步一次"),
    interval: int = typer.Option(20, "--interval", help="--watch 轮询间隔（秒）"),
    with_messages: bool = typer.Option(True, "--messages/--no-messages", help="是否同步消息内容"),
    task: str = typer.Option("", "--task", help="绑定平台任务 ID：给会话 checkout 装钩子，提交自动补 JW-Task"),
) -> None:
    """把本机 Pi 会话同步到平台（集中管理 + 审计，source=pi）。"""
    if not os.path.isdir(sessions_dir):
        typer.secho(f"未找到 pi 会话目录：{sessions_dir}（先用 pi 跑一次会话）", fg="yellow")
        raise typer.Exit(1)
    if task:
        typer.secho(f"已绑定任务 {task}：将给会话 checkout 的提交自动补 JW-Task 标记", fg="cyan")
    try:
        n = _sync_once(sessions_dir, with_messages, task)
        typer.secho(f"已同步 {n} 个 Pi 会话 → 平台", fg="green")
    except httpx.HTTPError as e:
        typer.secho(f"同步失败：{e}", fg="red")
        raise typer.Exit(1)
    if not watch:
        return
    typer.secho(f"进入监视模式，每 {interval}s 同步一次（Ctrl+C 退出）", fg="cyan")
    try:
        while True:
            time.sleep(interval)
            try:
                n = _sync_once(sessions_dir, with_messages, task)
                typer.echo(f"[{datetime.now().strftime('%H:%M:%S')}] 同步 {n} 会话")
            except httpx.HTTPError as e:
                typer.secho(f"本轮同步失败：{e}", fg="yellow")
    except KeyboardInterrupt:
        typer.secho("已停止同步", fg="cyan")
