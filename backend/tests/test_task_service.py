"""task_service 回归测试：唯一 ID + 双模式 + 去假 create_pr + GitLab 状态派生。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.core.security import Principal
from app.repositories import Repositories
from app.repositories.memory import MemoryRepository, MemorySingletonRepository
from app.schemas.project import Project
from app.schemas.settings import SystemSettings
from app.schemas.task import AgentTaskCreate, AgentTaskStatus, TaskMode
from app.services import gitlab_service, task_service


def _repos() -> Repositories:
    now = datetime(2026, 7, 20, tzinfo=timezone.utc)
    project = Project(id="proj_x", name="demo", repoUrl="http://git.local/d/demo.git", owner="z", createdAt=now)
    return Repositories(
        projects=MemoryRepository([project]),
        tasks=MemoryRepository(),
        environments=MemoryRepository(),
        sandbox=MemoryRepository(),
        skills=MemoryRepository(),
        knowledge=MemoryRepository(),
        audit=MemoryRepository(),
        tokens=MemoryRepository(),
        users=MemoryRepository(),
        opencode_sessions=MemoryRepository(),
        settings=MemorySingletonRepository(SystemSettings()),
    )


async def test_concurrent_create_unique_ids_and_consistent_fields() -> None:
    repos = _repos()
    principal = Principal(user="lisi", role="developer")
    # 未配网关 → 计划回退，创建很快 → 同秒/并发
    results = await asyncio.gather(*[
        task_service.create_task(
            repos, principal, AgentTaskCreate(projectId="proj_x", type="bugfix", branch="main", description=f"desc-{i}"), "opencode"
        )
        for i in range(8)
    ])
    ids = [t.id for t in results]
    assert len(set(ids)) == 8, "任务 ID 必须唯一（同秒/并发不冲突）"
    # 每个任务字段与各自输入一致（不串档）
    for i, t in enumerate(results):
        stored = await repos.tasks.get(t.id)
        assert stored is not None
        assert stored.description == f"desc-{i}"
    # 审计事件 ID 也应唯一
    audits = await repos.audit.list()
    assert len({a.id for a in audits}) == len(audits)


async def test_coordination_create_has_no_plan() -> None:
    """协调模式：状态 Open，不生成执行计划（client-side，无托管字段造假）。"""
    repos = _repos()
    principal = Principal(user="lisi", role="developer")
    t = await task_service.create_task(
        repos, principal,
        AgentTaskCreate(projectId="proj_x", type="bugfix", mode=TaskMode.coordination, branch="main", description="d"),
        "web",
    )
    assert t.mode == TaskMode.coordination
    assert t.status == AgentTaskStatus.open
    assert t.plan.steps == []
    assert t.changed_files == [] and t.test_results == []


async def test_hosted_create_has_plan() -> None:
    """托管模式：状态 Planning，生成计划（未配网关→回退步骤）。"""
    repos = _repos()
    principal = Principal(user="lisi", role="developer")
    t = await task_service.create_task(
        repos, principal,
        AgentTaskCreate(projectId="proj_x", type="bugfix", mode=TaskMode.hosted, branch="main", description="d"),
        "web",
    )
    assert t.mode == TaskMode.hosted
    assert t.status == AgentTaskStatus.planning
    assert len(t.plan.steps) >= 1


async def test_create_pr_without_gitlab_raises_not_fake() -> None:
    """去假：未配置 GitLab 时 create_pr 应抛错，绝不伪造 created=True。"""
    repos = _repos()  # 默认 settings 非 gitlab 连接器
    principal = Principal(user="lisi", role="developer")
    t = await task_service.create_task(
        repos, principal,
        AgentTaskCreate(projectId="proj_x", type="bugfix", mode=TaskMode.coordination, branch="main", description="d"),
        "web",
    )
    with pytest.raises(HTTPException):
        await task_service.create_pr(repos, principal, t.id, "web")
    stored = await repos.tasks.get(t.id)
    assert stored is not None and stored.pr.created is False


async def test_gitlab_state_derives_status(monkeypatch: pytest.MonkeyPatch) -> None:
    """gitlab_state：按 MR/提交派生状态并回写；真实 Diff 来自 compare。"""
    repos = _repos()
    principal = Principal(user="lisi", role="developer")
    t = await task_service.create_task(
        repos, principal,
        AgentTaskCreate(projectId="proj_x", type="bugfix", mode=TaskMode.coordination, branch="main", description="d"),
        "web",
    )

    async def fake_commits_for_task(*a, **k):
        return [{"id": "abc123", "title": "fix", "author": "lisi", "authored_at": "", "web_url": ""}]

    async def fake_commit_branches(*a, **k):
        return ["main", "feature/x"]

    async def fake_mr(*a, **k):
        return {"exists": True, "iid": 7, "state": "opened", "web_url": "http://mr/7",
                "title": "fix", "source_branch": "feature/x", "target_branch": "main", "merge_status": "can_be_merged"}

    async def fake_approvals(*a, **k):
        return "1/2"

    async def fake_pipeline(*a, **k):
        return {"status": "success", "web_url": "http://pl/1", "id": 1}

    async def fake_compare(repos_, url, frm, to):
        return {"commits": [{"id": "abc123"}], "diffs": [
            {"new_path": "a.py", "old_path": "a.py", "diff": "@@ -0,0 +1,2 @@\n+line1\n+line2\n"}
        ]}

    monkeypatch.setattr(gitlab_service, "commits_for_task", fake_commits_for_task)
    monkeypatch.setattr(gitlab_service, "commit_branches", fake_commit_branches)
    monkeypatch.setattr(gitlab_service, "get_merge_request_by_branch", fake_mr)
    monkeypatch.setattr(gitlab_service, "get_mr_approvals", fake_approvals)
    monkeypatch.setattr(gitlab_service, "latest_pipeline", fake_pipeline)
    monkeypatch.setattr(gitlab_service, "compare", fake_compare)

    state = await task_service.gitlab_state(repos, t.id)
    assert state.work_branch == "feature/x"  # 非默认分支
    assert state.commit_count == 1
    assert state.mr.exists and state.mr.state == "opened" and state.mr.approvals == "1/2"
    assert state.pipeline_status == "success"
    assert state.derived_status == AgentTaskStatus.in_review
    assert len(state.changed_files) == 1 and state.changed_files[0].path == "a.py"
    # 协调模式回写任务状态
    stored = await repos.tasks.get(t.id)
    assert stored is not None and stored.status == AgentTaskStatus.in_review


async def test_list_for_principal_scopes_and_sorts() -> None:
    """角色硬隔离可见 + 待处理置顶 + 筛选。"""
    repos = _repos()
    dev = Principal(user="lisi", role="developer")
    other = Principal(user="zhangsan", role="developer")
    admin = Principal(user="root", role="system_admin")
    reviewer = Principal(user="wangwu", role="reviewer")

    async def mk(who: Principal, mode: TaskMode) -> str:
        t = await task_service.create_task(
            repos, who, AgentTaskCreate(projectId="proj_x", type="bugfix", mode=mode, branch="main", description="d"), "web"
        )
        return t.id

    t1 = await mk(dev, TaskMode.hosted)          # Planning
    t2 = await mk(dev, TaskMode.coordination)    # Open
    t3 = await mk(other, TaskMode.coordination)  # Open（他人创建）

    # developer 硬隔离：只见本人创建
    assert {i.id for i in await task_service.list_for_principal(repos, dev)} == {t1, t2}

    # 令 t1 进入待批准计划 → developer 视角应「待处理」并置顶
    st = await repos.tasks.get(t1)
    st.status = AgentTaskStatus.waiting_for_plan_approval
    await repos.tasks.update(st)
    items = await task_service.list_for_principal(repos, dev)
    assert items[0].id == t1 and items[0].actionable is True
    assert not next(i for i in items if i.id == t2).actionable

    # admin 见全部
    assert len(await task_service.list_for_principal(repos, admin)) == 3

    # reviewer 见可评审态或本人创建：把 t3 置为评审中 → 可见
    st3 = await repos.tasks.get(t3)
    st3.status = AgentTaskStatus.in_review
    await repos.tasks.update(st3)
    rids = {i.id for i in await task_service.list_for_principal(repos, reviewer)}
    assert t3 in rids
    # reviewer 对 InReview 任务标记待处理
    assert next(i for i in await task_service.list_for_principal(repos, reviewer) if i.id == t3).actionable

    # 筛选：pending_only + 关键词
    pend = await task_service.list_for_principal(repos, admin, pending_only=True)
    assert all(i.actionable for i in pend)
    assert {i.id for i in await task_service.list_for_principal(repos, admin, q=t2[-6:])} == {t2}
