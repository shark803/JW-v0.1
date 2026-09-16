"""任务服务：建任务/建 PR（受治理 + 审计）。Web / OpenCode / CLI 共用，确保同一项目同一策略。"""

from __future__ import annotations

import os
import secrets
from datetime import datetime, timezone

from fastapi import HTTPException

from app.core.http import upstream_error
from app.core.security import Principal
from app.repositories import Repositories
from app.schemas.audit import RiskLevel
from app.schemas.task import (
    AgentTaskCreate,
    AgentTaskDetail,
    AgentTaskListItem,
    AgentTaskStatus,
    ChangedFile,
    ChangeType,
    ExecutionPlan,
    LogEntry,
    MergeRequestInfo,
    PlanStatus,
    PullRequest,
    RiskLevel as TaskRiskLevel,
    TaskGitLabState,
    TaskMode,
)
from app.services import audit_service, gateway_service
from app.services.gateway_service import GatewayError

# —— 任务可见性与「待处理」的角色矩阵（硬隔离，PRD §3.2 / §10）——
_SEE_ALL_ROLES = {"system_admin", "auditor", None}  # None = 开发回退（无令牌默认用户）不破坏 Web
_REVIEWABLE = {
    AgentTaskStatus.in_review,
    AgentTaskStatus.waiting_for_plan_approval,
    AgentTaskStatus.diff_generated,
    AgentTaskStatus.waiting_for_user_confirmation,
}
# 各角色「需我处理」的状态集合
_ACTIONABLE_OWNER = {  # developer / project_admin：仅本人创建的任务
    AgentTaskStatus.waiting_for_plan_approval,
    AgentTaskStatus.diff_generated,
    AgentTaskStatus.waiting_for_user_confirmation,
    AgentTaskStatus.failed,
}
_ACTIONABLE_REVIEWER = {AgentTaskStatus.in_review, AgentTaskStatus.waiting_for_plan_approval}
_ACTIONABLE_ADMIN = {
    AgentTaskStatus.waiting_for_plan_approval,
    AgentTaskStatus.in_review,
    AgentTaskStatus.diff_generated,
    AgentTaskStatus.waiting_for_user_confirmation,
    AgentTaskStatus.failed,
}


def _actionable_for(task: AgentTaskDetail, role: str | None, user: str) -> bool:
    """当前用户是否需要对该任务采取动作（按角色细分）。"""
    if role == "reviewer":
        return task.status in _ACTIONABLE_REVIEWER
    if role in ("developer", "project_admin"):
        return task.creator == user and task.status in _ACTIONABLE_OWNER
    if role in ("system_admin", None):
        return task.status in _ACTIONABLE_ADMIN
    return False  # auditor / viewer 只读


async def list_for_principal(
    repos: Repositories,
    principal: Principal,
    *,
    project_id: str | None = None,
    status: str | None = None,
    mode: str | None = None,
    q: str | None = None,
    pending_only: bool = False,
) -> list[AgentTaskListItem]:
    """按角色硬隔离可见任务，附「待处理」标记；待处理置顶 → 创建时间倒序。

    可见范围：system_admin/auditor 看全部；project_admin 看其名下项目或本人创建；
    reviewer 看可评审态或本人创建；developer/viewer 仅看本人创建。
    """
    role = principal.role
    user = principal.user
    tasks = await repos.tasks.list()

    owners: dict[str, str] = {}
    if role == "project_admin":
        owners = {p.id: p.owner for p in await repos.projects.list()}

    def _visible(t: AgentTaskDetail) -> bool:
        if role in _SEE_ALL_ROLES:
            return True
        if role == "project_admin":
            return owners.get(t.project_id) == user or t.creator == user
        if role == "reviewer":
            return t.status in _REVIEWABLE or t.creator == user
        return t.creator == user  # developer / viewer / 其他

    items = [t for t in tasks if _visible(t)]
    if project_id:
        items = [t for t in items if t.project_id == project_id]
    if status:
        items = [t for t in items if t.status.value == status]
    if mode:
        items = [t for t in items if t.mode.value == mode]
    if q:
        ql = q.lower()
        items = [
            t for t in items
            if ql in t.id.lower() or ql in (t.project_name or "").lower()
            or ql in t.branch.lower() or ql in t.type.lower() or ql in t.creator.lower()
        ]

    out: list[AgentTaskListItem] = []
    for t in items:
        li = AgentTaskListItem.model_validate(t, from_attributes=True)
        li.actionable = _actionable_for(t, role, user)
        out.append(li)
    if pending_only:
        out = [i for i in out if i.actionable]
    # 排序：先按创建时间倒序，再稳定地把待处理置顶
    out.sort(key=lambda i: i.created_at, reverse=True)
    out.sort(key=lambda i: not i.actionable)
    return out

_TYPE_LABEL = {
    "bugfix": "Bug 修复",
    "unittest": "单元测试生成",
    "refactor": "代码重构",
    "ci_fix": "CI 失败修复",
    "review": "代码 Review",
    "doc_gen": "文档生成",
}
_FALLBACK_STEPS = ["检索相关代码上下文", "生成执行计划，等待确认"]

_PLAN_SYSTEM = (
    "你是企业内网 AI Coding 平台的 Agent 规划器。根据任务类型与描述，"
    "生成一份可执行的分步计划，覆盖：定位代码 → 修改/新增 → 运行 build/test/lint → 产出 Diff。"
    "只输出步骤本身，每行一步，3-6 步，不要编号、不要多余解释。"
)


async def _generate_plan_steps(
    repos: Repositories, task_type: str, description: str, branch: str
) -> tuple[list[str], str]:
    """用模型网关生成执行计划步骤；未配置/失败则回退固定两步。返回 (steps, via)。"""
    label = _TYPE_LABEL.get(task_type, task_type)
    prompt = f"任务类型：{label}\n目标分支：{branch}\n任务描述：{description}\n\n请给出执行计划步骤。"
    try:
        text = await gateway_service.chat(
            repos,
            [{"role": "user", "content": prompt}],
            system=_PLAN_SYSTEM,
            max_tokens=512,
        )
    except GatewayError:
        return _FALLBACK_STEPS, "demo"

    steps: list[str] = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("-*").strip()
        # 去掉可能的「1. / 1、」前缀
        if line[:2].rstrip(".、").isdigit():
            line = line.split(".", 1)[-1].split("、", 1)[-1].strip()
        if line:
            steps.append(line)
    steps = steps[:6]
    return (steps or _FALLBACK_STEPS), ("gateway" if steps else "demo")


async def create_task(
    repos: Repositories,
    principal: Principal,
    payload: AgentTaskCreate,
    source: str,
) -> AgentTaskDetail:
    """创建 Agent 任务，统一绑定项目的环境包/沙箱策略（PRD §10 / §9）。

    双模式：coordination（client-side 协调，默认，不生成执行计划）/ hosted（平台托管执行，生成计划）。
    """
    project = await repos.projects.get(payload.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")

    env_id = project.environment_id or ""
    sandbox_id = project.sandbox_policy_id or ""
    now = datetime.now(timezone.utc)
    # 唯一 ID：毫秒 + 随机后缀，避免同秒/并发提交主键冲突（否则 add 报 500 = 提交失败）
    task_id = f"task_{int(now.timestamp() * 1000)}{secrets.token_hex(3)}"
    hosted = payload.mode == TaskMode.hosted

    if hosted:
        # 托管执行：由模型网关生成执行计划（未配置则回退固定两步）
        steps, plan_via = await _generate_plan_steps(
            repos, payload.type, payload.description, payload.branch
        )
        status = AgentTaskStatus.planning
        plan = ExecutionPlan(status=PlanStatus.pending, steps=steps)
        log_msg = f"经 {source} 创建任务（托管执行）· 计划 via {plan_via}"
        plan_note = f" · 计划 via {plan_via}"
    else:
        # 协调模式：不生成计划，状态由 GitLab 真实派生（初始 open）
        plan_via = "-"
        status = AgentTaskStatus.open
        plan = ExecutionPlan(status=PlanStatus.pending, steps=[])
        log_msg = f"经 {source} 创建任务（协调模式）· 状态随 GitLab 提交/MR 演进"
        plan_note = ""

    task = AgentTaskDetail(
        id=task_id,
        project_id=project.id,
        project_name=project.name,
        type=payload.type,
        mode=payload.mode,
        creator=principal.user,
        branch=payload.branch,
        status=status,
        environment_id=env_id,
        sandbox_policy_id=sandbox_id,
        created_at=now,
        description=payload.description,
        issue_ref=None,
        constraints=None,
        plan=plan,
        logs=[LogEntry(time=now.strftime("%H:%M:%S"), stage="context", message=log_msg, exit_code=0)],
        changed_files=[],
        test_results=[],
        pr=PullRequest(
            created=False,
            branch=f"ai/{payload.type}-{task_id}",  # work 分支建议（协调模式下客户端可提交到任意带 JW-Task 的分支）
            title=f"[AI] {payload.description[:40]}",
            description=f"关联任务 {task_id}",
            reviewer=project.owner,
            target_branch=payload.branch,
        ),
        audit=[],
    )
    await repos.tasks.add(task)
    await audit_service.record(
        repos,
        source=source,
        user=principal.user,
        project=project.name,
        event_type="创建 Agent 任务",
        risk=RiskLevel.mid,
        detail=f"{payload.mode.value} · {payload.type} · 环境包 {env_id or '未绑定'} · 沙箱 {sandbox_id or '未绑定'}{plan_note}",
    )
    return task


async def create_pr(
    repos: Repositories,
    principal: Principal,
    task_id: str,
    source: str,
) -> AgentTaskDetail:
    task = await repos.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    project = await repos.projects.get(task.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")

    from app.services import gitlab_service
    from app.services.gitlab_service import GitLabError

    # 源分支：协调模式用带 JW-Task 提交推导的 work 分支；无提交则回退建议分支
    target = task.pr.target_branch or task.branch
    try:
        work, _ = await _resolve_work_branch(repos, project, task)
        mr = await gitlab_service.create_merge_request(
            repos,
            project.repo_url,
            source_branch=work,
            target_branch=target,
            title=task.pr.title,
            description=task.pr.description,
        )
    except GitLabError as e:
        # 去假：GitLab 不可用/失败即如实报错，不再伪造 created=True
        raise upstream_error(e.status_code, e.message) from e

    task.pr.branch = work
    task.pr.url = mr["webUrl"]
    task.pr.created = True
    task.status = (
        AgentTaskStatus.pr_created if task.mode == TaskMode.hosted else AgentTaskStatus.in_review
    )
    await repos.tasks.update(task)
    await audit_service.record(
        repos,
        source=source,
        user=principal.user,
        project=task.project_name,
        event_type="创建 PR/MR",
        risk=RiskLevel.high,
        detail=f"MR !{mr['iid']} {work} → {target} · {mr['webUrl']}",
    )
    return task


async def _resolve_work_branch(repos: Repositories, project, task: AgentTaskDetail) -> tuple[str, int]:
    """推导任务的 work 分支：取带 JW-Task 的最新提交所在的非默认分支；无提交则回退 task.pr.branch。

    返回 (work_branch, commit_count)。
    """
    from app.services import gitlab_service

    commits = await gitlab_service.commits_for_task(repos, project.repo_url, task.id)
    if not commits:
        return task.pr.branch, 0
    latest_sha = commits[0]["id"]
    default = task.pr.target_branch or task.branch
    branches = await gitlab_service.commit_branches(repos, project.repo_url, latest_sha)
    work = next((b for b in branches if b != default), None) or (branches[0] if branches else task.pr.branch)
    return work, len(commits)


def _changed_files_from_diffs(diffs: list[dict]) -> list[ChangedFile]:
    """把 GitLab compare 的 diffs 转成任务 ChangedFile（真实变更，取代伪造）。"""
    out: list[ChangedFile] = []
    for d in diffs:
        if d.get("new_file"):
            ct = ChangeType.added
        elif d.get("deleted_file"):
            ct = ChangeType.deleted
        else:
            ct = ChangeType.modified
        path = d.get("new_path") or d.get("old_path") or ""
        diff_text = d.get("diff", "") or ""
        added = sum(1 for ln in diff_text.splitlines() if ln.startswith("+") and not ln.startswith("+++"))
        if added > 100:
            risk = TaskRiskLevel.high
        elif "test" in path.lower():
            risk = TaskRiskLevel.low
        else:
            risk = TaskRiskLevel.mid
        out.append(
            ChangedFile(path=path, change_type=ct, summary=f"新增 {added} 行", risk=risk, diff=diff_text)
        )
    return out


async def gitlab_state(repos: Repositories, task_id: str) -> TaskGitLabState:
    """实时拉取任务的 GitLab 状态：work 分支、ahead/behind、MR、流水线、真实 Diff，并派生状态。

    协调模式据此回写 task.status（镜像 GitLab）。任何 GitLab 读失败向上抛 GitLabError。
    """
    from app.services import gitlab_service
    from app.services.gitlab_service import GitLabError

    task = await repos.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    project = await repos.projects.get(task.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")

    target = task.pr.target_branch or task.branch or "main"
    work, commit_count = await _resolve_work_branch(repos, project, task)

    mr_raw = await gitlab_service.get_merge_request_by_branch(repos, project.repo_url, work)
    approvals = None
    if mr_raw.get("exists") and mr_raw.get("iid"):
        approvals = await gitlab_service.get_mr_approvals(repos, project.repo_url, mr_raw["iid"])

    pipeline = await gitlab_service.latest_pipeline(repos, project.repo_url, work)
    pl_status = pipeline["status"] if pipeline else None
    pl_url = pipeline["web_url"] if pipeline else None

    ahead, behind, branch_exists, changed = 0, 0, False, []
    try:
        cmp = await gitlab_service.compare(repos, project.repo_url, target, work)
        ahead = len(cmp["commits"])
        changed = _changed_files_from_diffs(cmp["diffs"])
        branch_exists = True
    except GitLabError:
        pass  # work 分支可能尚不存在
    if branch_exists:
        try:
            rev = await gitlab_service.compare(repos, project.repo_url, work, target)
            behind = len(rev["commits"])
        except GitLabError:
            pass

    state = mr_raw.get("state", "none") if mr_raw.get("exists") else "none"
    if state == "merged":
        derived = AgentTaskStatus.merged
    elif state == "closed":
        derived = AgentTaskStatus.closed
    elif state == "opened":
        derived = AgentTaskStatus.in_review
    elif commit_count > 0:
        derived = AgentTaskStatus.in_progress
    else:
        derived = AgentTaskStatus.open

    # 协调模式：把派生状态回写为任务状态（镜像 GitLab），不影响托管执行流
    if task.mode == TaskMode.coordination and task.status != derived:
        task.status = derived
        await repos.tasks.update(task)

    return TaskGitLabState(
        work_branch=work,
        target_branch=target,
        branch_exists=branch_exists,
        ahead=ahead,
        behind=behind,
        commit_count=commit_count,
        mr=MergeRequestInfo(
            exists=mr_raw.get("exists", False),
            iid=mr_raw.get("iid"),
            state=state,
            web_url=mr_raw.get("web_url"),
            title=mr_raw.get("title", ""),
            source_branch=mr_raw.get("source_branch", ""),
            target_branch=mr_raw.get("target_branch", ""),
            merge_status=mr_raw.get("merge_status"),
            approvals=approvals,
            pipeline_status=pl_status,
            pipeline_url=pl_url,
        ),
        pipeline_status=pl_status,
        pipeline_url=pl_url,
        derived_status=derived,
        changed_files=changed,
    )


async def apply_to_branch(
    repos: Repositories,
    principal: Principal,
    task_id: str,
    source: str,
) -> AgentTaskDetail:
    """把执行产出的变更提交到 ai/* 临时分支（宿主侧 commit/push），绝不写保护分支。

    复用 execute 阶段保留的 workspace；若已回收则要求重新执行。
    """
    from app.services import execution_service as ex

    task = await repos.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")

    workspace = ex.workspace_path(task_id)
    if not os.path.isdir(workspace):
        raise HTTPException(status_code=409, detail="workspace 已回收，请重新执行任务")

    project = await repos.projects.get(task.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")

    branch = task.pr.branch
    # 本地提交（配置临时提交者，避免依赖宿主 git 全局配置）
    await ex._run_host("git", "-C", workspace, "config", "user.email", "agent@jw.local")
    await ex._run_host("git", "-C", workspace, "config", "user.name", "JW Agent")
    await ex._run_host("git", "-C", workspace, "checkout", "-B", branch)
    await ex._run_host("git", "-C", workspace, "add", "-A")
    # 提交信息带任务尾注，便于平台按 task_id 关联真实提交
    commit_msg = f"{task.pr.title}\n\nJW-Task: {task.id}"
    code, _o, _e = await ex._run_host(
        "git", "-C", workspace, "commit", "-m", commit_msg, timeout=60
    )
    if code != 0:
        # 无变更可提交也视为成功（幂等）
        pass

    auth_url = await ex._authenticated_repo_url(repos, project.repo_url)
    code, _o, err = await ex._run_host(
        "git", "-C", workspace, "push", "-f", auth_url, f"HEAD:{branch}", timeout=180
    )
    if code != 0:
        raise HTTPException(status_code=502, detail=f"推送分支失败：{(err or '未知错误')[:160]}")

    task.logs.append(
        LogEntry(
            time=datetime.now(timezone.utc).strftime("%H:%M:%S"),
            stage="git",
            message=f"应用到临时分支 {branch}",
            exit_code=0,
        )
    )
    await repos.tasks.update(task)
    await audit_service.record(
        repos,
        source=source,
        user=principal.user,
        project=task.project_name,
        event_type="应用到临时分支",
        risk=RiskLevel.high,
        detail=f"{branch}（{project.name}）",
    )
    return task

