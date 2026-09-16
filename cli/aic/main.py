"""aic —— 精卫 FDE 平台 CLI（PRD §7.4）。所有动作经平台、受治理、入审计（source=cli）。"""

from __future__ import annotations

import typer

from aic import client, config
from aic.opencode import opencode_app
from aic.pi import pi_app

app = typer.Typer(help="精卫 FDE 平台 CLI（aic）", no_args_is_help=True)
project_app = typer.Typer(help="项目相关", no_args_is_help=True)
task_app = typer.Typer(help="Agent 任务相关", no_args_is_help=True)
app.add_typer(project_app, name="project")
app.add_typer(task_app, name="task")
app.add_typer(opencode_app, name="opencode")
app.add_typer(pi_app, name="pi")


def _project_or_die(project: str | None) -> str:
    pid = project or config.current_project()
    if not pid:
        typer.secho("未指定项目：用 --project 或先 `aic project use <id>`", fg="red")
        raise typer.Exit(1)
    return pid


@app.command()
def login(
    token: str = typer.Option(..., "--token", "-t", help="个人访问令牌（集成接入页签发）"),
    url: str = typer.Option(config.DEFAULT_API, "--url", help="平台 API 基址"),
) -> None:
    """保存令牌与平台地址到 ~/.config/jw/config.toml。"""
    data = config.load()
    data["token"] = token
    data["apiUrl"] = url
    config.save(data)
    typer.secho(f"已登录：{url}", fg="green")


@project_app.command("list")
def project_list() -> None:
    """列出项目。"""
    for p in client.request("GET", "/projects"):
        mark = "*" if p["id"] == config.current_project() else " "
        typer.echo(f"{mark} {p['id']:<18} {p['name']:<22} {p.get('status','')}")


@project_app.command("use")
def project_use(project_id: str = typer.Argument(...)) -> None:
    """设为当前项目。"""
    data = config.load()
    data["project"] = project_id
    config.save(data)
    typer.secho(f"当前项目：{project_id}", fg="green")


@project_app.command("clone")
def project_clone(
    project: str = typer.Argument(None, help="项目 ID，缺省用当前项目"),
    directory: str = typer.Option(None, "--dir", "-d", help="目标目录，默认用仓库名"),
) -> None:
    """把项目仓库克隆到本地（用平台配置的 GitLab 令牌，供 VSCode/OpenCode 使用）。"""
    import subprocess

    pid = _project_or_die(project)
    info = client.request("GET", f"/projects/{pid}/clone-info")
    url, path = info["cloneUrl"], info["path"]
    dest = directory or path.split("/")[-1]
    typer.secho(f"克隆 {path} → {dest} …", fg="cyan")
    result = subprocess.run(["git", "clone", url, dest])
    if result.returncode != 0:
        typer.secho("克隆失败（确认平台已配置 GitLab 且仓库存在）", fg="red")
        raise typer.Exit(result.returncode)
    typer.secho(f"完成：{dest}（默认分支 {info['defaultBranch']}）", fg="green")
    typer.secho("提示：令牌已写入该仓库 .git/config，勿外传该目录的凭据。", fg="yellow")


@app.command()
def ask(
    question: str = typer.Argument(...),
    project: str = typer.Option(None, "--project", "-p"),
    branch: str = typer.Option("main", "--branch", "-b"),
    collections: str = typer.Option("", "--collections", help="逗号分隔的知识库集合 ID"),
) -> None:
    """代码问答（带引用）。"""
    body = {
        "projectId": _project_or_die(project),
        "branch": branch,
        "taskType": "code_qa",
        "question": question,
        "contextSources": ["repo", "readme"],
        "collections": [c for c in collections.split(",") if c],
    }
    resp = client.request("POST", "/workbench/ask", json=body)
    typer.echo(resp["answer"])
    if resp.get("codeCitations"):
        typer.secho("\n代码引用:", fg="cyan")
        for c in resp["codeCitations"]:
            typer.echo(f"  {c['path']}:{c['lineStart']}-{c['lineEnd']}  ({c['reason']})")
    if resp.get("docCitations"):
        typer.secho("文档引用:", fg="cyan")
        for d in resp["docCitations"]:
            typer.echo(f"  {d['title']} · {d['section']}  {d['url']}")


@task_app.command("create")
def task_create(
    message: str = typer.Option(..., "--message", "-m", help="任务描述"),
    type_: str = typer.Option("bugfix", "--type", help="bugfix/unittest/refactor/..."),
    branch: str = typer.Option("main", "--branch", "-b"),
    mode: str = typer.Option("coordination", "--mode", help="coordination（协调，默认）/ hosted（平台执行）"),
    project: str = typer.Option(None, "--project", "-p"),
) -> None:
    """创建 Agent 任务（自动绑定项目沙箱/环境）。"""
    body = {"projectId": _project_or_die(project), "type": type_, "mode": mode, "branch": branch, "description": message}
    t = client.request("POST", "/tasks", json=body)
    typer.secho(f"已创建任务 {t['id']}（{t['status']} · {t.get('mode', mode)}）", fg="green")
    typer.echo(f"  环境包 {t['environmentId'] or '未绑定'} · 沙箱 {t['sandboxPolicyId'] or '未绑定'}")


@task_app.command("status")
def task_status(task_id: str = typer.Argument(...)) -> None:
    """查看任务状态与执行计划。"""
    t = client.request("GET", f"/tasks/{task_id}")
    typer.echo(f"{t['id']}  {t['type']}  状态={t['status']}  计划={t['plan']['status']}")
    for i, step in enumerate(t["plan"]["steps"], 1):
        typer.echo(f"  {i}. {step}")


@task_app.command("diff")
def task_diff(task_id: str = typer.Argument(...)) -> None:
    """查看任务文件变更。"""
    t = client.request("GET", f"/tasks/{task_id}")
    files = t.get("changedFiles", [])
    if not files:
        typer.echo("（暂无文件变更）")
        return
    for f in files:
        typer.secho(f"\n# {f['path']}  [{f['changeType']}] 风险={f['risk']}", fg="cyan")
        typer.echo(f["diff"])


@task_app.command("pr")
def task_pr(task_id: str = typer.Argument(...)) -> None:
    """为任务创建 PR/MR。"""
    t = client.request("POST", f"/tasks/{task_id}/pr")
    typer.secho(f"PR 已创建：{t['pr']['branch']} → {t['pr']['targetBranch']}（{t['status']}）", fg="green")


if __name__ == "__main__":
    app()
