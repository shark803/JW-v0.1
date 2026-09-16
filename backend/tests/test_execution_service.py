"""execution_service 治理降级路径测试：无 docker 时优雅报「沙箱不可用」，不降级宿主执行。"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.core.security import Principal
from app.repositories import Repositories
from app.repositories.memory import MemoryRepository, MemorySingletonRepository
from app.schemas.project import Project
from app.schemas.settings import SystemSettings
from app.schemas.task import (
    AgentTaskDetail,
    AgentTaskStatus,
    ExecutionPlan,
    LogEntry,
    PlanStatus,
    PullRequest,
)
from app.services import execution_service


def _repos_with_task() -> Repositories:
    now = datetime(2026, 7, 7, tzinfo=timezone.utc)
    project = Project(
        id="proj_x",
        name="demo-service",
        repoUrl="http://git.local/demo/demo-service.git",
        owner="tester",
        createdAt=now,
    )
    task = AgentTaskDetail(
        id="task_x",
        project_id="proj_x",
        project_name="demo-service",
        type="bugfix",
        creator="tester",
        branch="main",
        status=AgentTaskStatus.sandbox_preparing,
        environment_id="",
        sandbox_policy_id="",
        created_at=now,
        description="修复示例缺陷",
        plan=ExecutionPlan(status=PlanStatus.approved, steps=["定位", "修复"]),
        logs=[LogEntry(time="00:00:00", stage="context", message="创建", exit_code=0)],
        changed_files=[],
        test_results=[],
        pr=PullRequest(
            created=False,
            branch="ai/bugfix-task_x",
            title="[AI] 修复示例缺陷",
            description="待生成",
            reviewer="tester",
            target_branch="main",
        ),
        audit=[],
    )
    return Repositories(
        projects=MemoryRepository([project]),
        tasks=MemoryRepository([task]),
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


async def test_run_task_sandbox_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    """docker 不可用 → 任务置 failed，日志含「沙箱不可用」，且写了审计。"""

    async def _no_docker() -> bool:
        return False

    monkeypatch.setattr(execution_service.sandbox_runner, "docker_available", _no_docker)

    repos = _repos_with_task()
    principal = Principal(user="tester", role="developer")
    result = await execution_service.run_task(repos, principal, "task_x", "web")

    assert result.status == AgentTaskStatus.failed
    assert any("沙箱不可用" in log.message for log in result.logs)
    audits = await repos.audit.list()
    assert any(e.event_type == "执行失败" for e in audits)


async def test_run_task_requires_approved_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    """计划未批准 → 409。"""
    from fastapi import HTTPException

    repos = _repos_with_task()
    task = await repos.tasks.get("task_x")
    assert task is not None
    task.plan.status = PlanStatus.pending
    await repos.tasks.update(task)

    principal = Principal(user="tester", role="developer")
    with pytest.raises(HTTPException) as exc:
        await execution_service.run_task(repos, principal, "task_x", "web")
    assert exc.value.status_code == 409
