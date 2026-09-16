"""opencode_sync_service 单元测试：会话镜像 upsert + 项目匹配 + 消息覆盖。"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.core.security import Principal
from app.repositories import Repositories
from app.repositories.memory import MemoryRepository, MemorySingletonRepository
from app.schemas.opencode import (
    MessageSyncBatch,
    OpenCodeMessageItem,
    OpenCodeSessionSummary,
    SessionSyncBatch,
)
from app.schemas.project import Project
from app.schemas.settings import SystemSettings
from app.services import opencode_sync_service as svc


def _repos(projects: list[Project] | None = None) -> Repositories:
    return Repositories(
        projects=MemoryRepository(projects or []),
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


def _principal() -> Principal:
    return Principal(user="lisi", role="developer")


async def test_sync_sessions_matches_project_and_audits() -> None:
    now = datetime(2026, 7, 8, tzinfo=timezone.utc)
    project = Project(
        id="proj_x", name="payment-service",
        repoUrl="git@git.local:pay/payment-service.git", owner="z", createdAt=now,
    )
    repos = _repos([project])
    batch = SessionSyncBatch(sessions=[
        OpenCodeSessionSummary(
            id="ses_1", title="修复幂等", directory="/home/dev/payment-service",
            model="deepseek-v4-pro", message_count=0,
        )
    ])
    res = await svc.sync_sessions(repos, _principal(), "opencode", batch)
    assert res["created"] == 1

    sessions = await svc.list_sessions(repos)
    assert len(sessions) == 1
    assert sessions[0].project_id == "proj_x"       # 按目录匹配到项目
    assert sessions[0].source == "opencode"
    audits = await repos.audit.list()
    assert any(e.event_type == "Agent 会话同步" for e in audits)


async def test_sync_sessions_unassigned_when_no_match() -> None:
    repos = _repos([])
    batch = SessionSyncBatch(sessions=[
        OpenCodeSessionSummary(id="ses_2", title="随手会话", directory="/tmp/whatever")
    ])
    await svc.sync_sessions(repos, _principal(), "opencode", batch)
    s = (await svc.list_sessions(repos))[0]
    assert s.project_id is None  # 匹配不到 → 未归属

    # 再次同步不应重复建（created=0）
    res2 = await svc.sync_sessions(repos, _principal(), "opencode", batch)
    assert res2["created"] == 0


async def test_sync_sessions_stores_and_filters_task_id() -> None:
    """--task 落库：批次级 task_id 写入会话，可按 task_id 过滤；后续无 task 同步不清空。"""
    repos = _repos([])
    batch = SessionSyncBatch(
        sessions=[OpenCodeSessionSummary(id="ses_t", title="带任务", directory="/tmp/x")],
        task_id="task_123",
    )
    await svc.sync_sessions(repos, _principal(), "opencode", batch)
    assert (await svc.list_sessions(repos))[0].task_id == "task_123"
    # 按 task_id 过滤
    filtered = await svc.list_sessions(repos, task_id="task_123")
    assert len(filtered) == 1 and filtered[0].id == "ses_t"
    assert await svc.list_sessions(repos, task_id="other") == []
    # 不带 task_id 再同步：保留已有关联（不清空）
    batch2 = SessionSyncBatch(sessions=[OpenCodeSessionSummary(id="ses_t", title="带任务", directory="/tmp/x")])
    await svc.sync_sessions(repos, _principal(), "opencode", batch2)
    assert (await svc.list_sessions(repos))[0].task_id == "task_123"


async def test_sync_messages_overwrites_and_counts() -> None:
    repos = _repos([])
    await svc.sync_sessions(
        repos, _principal(), "opencode",
        SessionSyncBatch(sessions=[OpenCodeSessionSummary(id="ses_3", title="t")]),
    )
    await svc.sync_messages(
        repos, _principal(), "ses_3",
        MessageSyncBatch(messages=[
            OpenCodeMessageItem(role="user", text="你好"),
            OpenCodeMessageItem(role="assistant", text="您好", tools=["read"]),
        ]),
    )
    detail = await svc.get_session(repos, "ses_3")
    assert detail is not None
    assert detail.message_count == 2
    assert detail.messages[1].tools == ["read"]
