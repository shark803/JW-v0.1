from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import PlainTextResponse

from app.core.http import upstream_error
from app.core.permissions import require_roles
from app.core.security import Principal, current_principal, resolve_source
from app.repositories import get_repositories
from app.schemas.audit import RiskLevel
from app.schemas.opencode import OpenCodeSessionSummary
from app.schemas.repo import RepoCommit
from app.schemas.task import (
    AgentTaskCreate,
    AgentTaskDetail,
    AgentTaskListItem,
    AgentTaskStatus,
    PlanStatus,
    TaskGitLabState,
    TaskMode,
)
from app.schemas.user import Role
from app.services import (
    audit_service,
    execution_service,
    gitlab_service,
    opencode_sync_service,
    task_service,
)
from app.services.gitlab_service import GitLabError

router = APIRouter()

# 发起/审批任务、建 PR：开发者 / 项目管理员 / Reviewer（system_admin 隐式）
_exec = [Depends(require_roles(Role.developer, Role.project_admin, Role.reviewer))]


def _source(header: str | None) -> str:
    return resolve_source("web", header)


async def _require_hosted(task_id: str) -> AgentTaskDetail:
    """托管执行专用动作（execute/apply/patch）的前置校验：任务须存在且为 hosted 模式。"""
    task = await get_repositories().tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    if task.mode != TaskMode.hosted:
        raise HTTPException(
            status_code=409,
            detail="协调模式任务不走平台执行：请在本机用 OpenCode/Pi/VSCode 完成并提交（带 JW-Task），平台按 GitLab 状态镜像",
        )
    return task


@router.get("", response_model=list[AgentTaskListItem], summary="Agent 任务列表（按角色可见，待处理置顶+最新在前）")
async def list_tasks(
    principal: Principal = Depends(current_principal),
    project_id: str | None = Query(default=None, alias="projectId"),
    status_: str | None = Query(default=None, alias="status"),
    mode: str | None = None,
    q: str | None = None,
    pending_only: bool = Query(default=False, alias="pendingOnly"),
) -> list[AgentTaskListItem]:
    """按当前用户角色硬隔离可见任务，附「待处理」标记；支持项目/状态/模式/关键词筛选。"""
    return await task_service.list_for_principal(
        get_repositories(),
        principal,
        project_id=project_id,
        status=status_,
        mode=mode,
        q=q,
        pending_only=pending_only,
    )


@router.post("", response_model=AgentTaskDetail, status_code=status.HTTP_201_CREATED, summary="创建 Agent 任务", dependencies=_exec)
async def create_task(
    payload: AgentTaskCreate,
    principal: Principal = Depends(current_principal),
    x_jw_source: str | None = Header(default=None, alias="X-JW-Source"),
) -> AgentTaskDetail:
    """创建任务（Web / OpenCode / CLI 共用），统一绑定项目环境包/沙箱并写审计。"""
    return await task_service.create_task(get_repositories(), principal, payload, _source(x_jw_source))


@router.get("/{task_id}", response_model=AgentTaskDetail, summary="Agent 任务详情")
async def get_task(task_id: str) -> AgentTaskDetail:
    task = await get_repositories().tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    return task


@router.get("/{task_id}/commits", response_model=list[RepoCommit], summary="任务关联的真实提交（按 task_id 匹配）")
async def task_commits(task_id: str) -> list[RepoCommit]:
    """扫描任务相关分支，返回提交信息含本 task_id 的真实 GitLab 提交（含 VSCode 推上来的）。"""
    repos = get_repositories()
    task = await repos.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    project = await repos.projects.get(task.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")
    try:
        commits = await gitlab_service.commits_for_task(repos, project.repo_url, task.id)
    except GitLabError as e:
        raise upstream_error(e.status_code, e.message) from e
    return [RepoCommit(**c) for c in commits]


@router.get("/{task_id}/gitlab-state", response_model=TaskGitLabState, summary="任务实时 GitLab 状态（MR/流水线/Diff/ahead-behind）")
async def task_gitlab_state(task_id: str) -> TaskGitLabState:
    """实时拉取任务的 GitLab 状态并派生任务状态（协调模式据此镜像）。真实报错向上抛。"""
    try:
        return await task_service.gitlab_state(get_repositories(), task_id)
    except GitLabError as e:
        raise upstream_error(e.status_code, e.message) from e


@router.get("/{task_id}/sessions", response_model=list[OpenCodeSessionSummary], summary="任务关联的 Agent 会话")
async def task_sessions(task_id: str) -> list[OpenCodeSessionSummary]:
    """列出结构化关联到本任务的 OpenCode/Pi 会话（aic sync --task 落库的 task_id）。"""
    repos = get_repositories()
    if await repos.tasks.get(task_id) is None:
        raise HTTPException(status_code=404, detail="task not found")
    return await opencode_sync_service.list_sessions(repos, task_id=task_id)


@router.post("/{task_id}/plan/approve", response_model=AgentTaskDetail, summary="批准执行计划", dependencies=_exec)
async def approve_plan(
    task_id: str,
    principal: Principal = Depends(current_principal),
    x_jw_source: str | None = Header(default=None, alias="X-JW-Source"),
) -> AgentTaskDetail:
    repos = get_repositories()
    task = await repos.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    task.plan.status = PlanStatus.approved
    task.status = AgentTaskStatus.sandbox_preparing
    await repos.tasks.update(task)
    await audit_service.record(
        repos,
        source=_source(x_jw_source),
        user=principal.user,
        project=task.project_name,
        event_type="批准执行计划",
        risk=RiskLevel.mid,
        detail=f"任务 {task.id}",
    )
    return task


@router.post("/{task_id}/plan/reject", response_model=AgentTaskDetail, summary="拒绝执行计划", dependencies=_exec)
async def reject_plan(
    task_id: str,
    principal: Principal = Depends(current_principal),
    x_jw_source: str | None = Header(default=None, alias="X-JW-Source"),
) -> AgentTaskDetail:
    repos = get_repositories()
    task = await repos.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    task.plan.status = PlanStatus.rejected
    task.status = AgentTaskStatus.rejected
    await repos.tasks.update(task)
    await audit_service.record(
        repos,
        source=_source(x_jw_source),
        user=principal.user,
        project=task.project_name,
        event_type="拒绝执行计划",
        risk=RiskLevel.mid,
        detail=f"任务 {task.id}",
    )
    return task


@router.post("/{task_id}/pr", response_model=AgentTaskDetail, summary="创建 PR/MR", dependencies=_exec)
async def create_pr(
    task_id: str,
    principal: Principal = Depends(current_principal),
    x_jw_source: str | None = Header(default=None, alias="X-JW-Source"),
) -> AgentTaskDetail:
    return await task_service.create_pr(get_repositories(), principal, task_id, _source(x_jw_source))


@router.post("/{task_id}/execute", response_model=AgentTaskDetail, summary="执行 Agent 任务（隔离沙箱）", dependencies=_exec)
async def execute_task(
    task_id: str,
    principal: Principal = Depends(current_principal),
    x_jw_source: str | None = Header(default=None, alias="X-JW-Source"),
) -> AgentTaskDetail:
    """在容器隔离沙箱中执行已批准计划的任务：clone → 改码 → build/test/lint → 产出 Diff。"""
    await _require_hosted(task_id)
    return await execution_service.run_task(get_repositories(), principal, task_id, _source(x_jw_source))


@router.post("/{task_id}/apply", response_model=AgentTaskDetail, summary="应用变更到临时分支", dependencies=_exec)
async def apply_to_branch(
    task_id: str,
    principal: Principal = Depends(current_principal),
    x_jw_source: str | None = Header(default=None, alias="X-JW-Source"),
) -> AgentTaskDetail:
    """把执行产出的变更提交并推送到 ai/* 临时分支（不写保护分支）。"""
    await _require_hosted(task_id)
    return await task_service.apply_to_branch(get_repositories(), principal, task_id, _source(x_jw_source))


@router.get("/{task_id}/patch", response_class=PlainTextResponse, summary="下载 Patch", dependencies=_exec)
async def download_patch(
    task_id: str,
    principal: Principal = Depends(current_principal),
    x_jw_source: str | None = Header(default=None, alias="X-JW-Source"),
) -> PlainTextResponse:
    """把任务的文件变更拼成 unified diff 补丁返回下载（用已存 diff，离线可用）。"""
    repos = get_repositories()
    task = await repos.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    if not task.changed_files:
        raise HTTPException(status_code=409, detail="尚无文件变更，无法生成 Patch")
    patch = "\n".join(f.diff.rstrip("\n") for f in task.changed_files) + "\n"
    await audit_service.record(
        repos,
        source=_source(x_jw_source),
        user=principal.user,
        project=task.project_name,
        event_type="下载 Patch",
        risk=RiskLevel.mid,
        detail=f"任务 {task.id}（{len(task.changed_files)} 文件）",
    )
    return PlainTextResponse(
        content=patch,
        headers={"Content-Disposition": f'attachment; filename="task_{task_id}.patch"'},
    )

