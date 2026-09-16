"""OpenCode 会话同步服务：把本机 OpenCode 会话镜像到平台，做集中管理 + 审计。

本机同步桥（aic opencode sync）推送会话摘要与消息快照到平台；平台落库、按目录/仓库归到项目、
写审计。平台不反向操控本机会话（仅观测/镜像）。对齐单一治理平面（见 opencode-ide-integration-intent）。
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.security import Principal
from app.repositories import Repositories
from app.schemas.audit import RiskLevel
from app.schemas.opencode import (
    MessageSyncBatch,
    OpenCodeSessionDetail,
    OpenCodeSessionSummary,
    SessionSyncBatch,
)
from app.services import audit_service


def _repo_tail(repo_url: str) -> str:
    """从 repoUrl 取项目短名：git@h:ns/proj.git / http://h/ns/proj.git → proj。"""
    if not repo_url:
        return ""
    tail = repo_url.rstrip("/").removesuffix(".git").replace(":", "/").split("/")[-1]
    return tail


async def _match_project(repos: Repositories, directory: str) -> tuple[str | None, str | None]:
    """按会话工作目录匹配平台项目（比对项目名 / 仓库短名出现在目录路径中）。匹配不到返回 (None, None)。"""
    d = (directory or "").rstrip("/")
    if not d:
        return None, None
    base = d.split("/")[-1]
    projects = await repos.projects.list()
    for p in projects:
        tail = _repo_tail(p.repo_url)
        if p.name and (p.name == base or p.name in d):
            return p.id, p.name
        if tail and (tail == base or tail in d):
            return p.id, p.name
    return None, None


async def sync_sessions(
    repos: Repositories,
    principal: Principal,
    source: str,
    batch: SessionSyncBatch,
) -> dict:
    """upsert 会话摘要；归属项目；对新会话写审计。返回 {synced, created}。"""
    created = 0
    for s in batch.sessions:
        existing = await repos.opencode_sessions.get(s.id)
        project_id, project_name = await _match_project(repos, s.directory)
        # task 关联：会话级 > 批次级 > 已有值（同步未带 task 时不清空）
        task_id = s.task_id or batch.task_id or (existing.task_id if existing else None)
        detail = OpenCodeSessionDetail(
            id=s.id,
            title=s.title,
            source=source or s.source,
            user=principal.user,
            project_id=project_id,
            project_name=project_name,
            task_id=task_id,
            directory=s.directory,
            model=s.model,
            message_count=s.message_count,
            created_at=s.created_at,
            updated_at=s.updated_at,
            last_activity_at=s.last_activity_at,
            messages=existing.messages if existing else [],  # 消息由 sync_messages 覆盖
        )
        if existing is None:
            await repos.opencode_sessions.add(detail)
            created += 1
            await audit_service.record(
                repos,
                source=source,
                user=principal.user,
                project=project_name or "(未归属)",
                event_type="Agent 会话同步",
                risk=RiskLevel.low,
                detail=f"会话 {s.id} · {s.title[:40]} · dir {s.directory}",
            )
        else:
            await repos.opencode_sessions.update(detail)
    return {"synced": len(batch.sessions), "created": created}


async def sync_messages(
    repos: Repositories,
    principal: Principal,
    session_id: str,
    batch: MessageSyncBatch,
) -> dict:
    """覆盖写某会话的消息快照，并刷新消息数/最近活动。"""
    session = await repos.opencode_sessions.get(session_id)
    if session is None:
        # 消息先到、会话未先注册：建一个占位会话
        session = OpenCodeSessionDetail(id=session_id, user=principal.user, source="opencode")
    session.messages = batch.messages
    session.message_count = len(batch.messages)
    last = batch.messages[-1].created_at if batch.messages else None
    session.last_activity_at = last or datetime.now(timezone.utc)
    await repos.opencode_sessions.update(session)
    return {"sessionId": session_id, "messages": len(batch.messages)}


async def list_sessions(
    repos: Repositories,
    *,
    project_id: str | None = None,
    source: str | None = None,
    task_id: str | None = None,
) -> list[OpenCodeSessionSummary]:
    """集中管理视图：列出已同步会话（可按项目/来源/任务过滤），按最近活动倒序。"""
    where: dict[str, object] = {}
    if project_id:
        where["project_id"] = project_id
    if source:
        where["source"] = source
    items = await repos.opencode_sessions.list(**where)
    summaries = [OpenCodeSessionSummary.model_validate(i, from_attributes=True) for i in items]
    if task_id:  # task_id 未建索引，Python 过滤
        summaries = [s for s in summaries if s.task_id == task_id]
    summaries.sort(key=lambda s: s.last_activity_at or s.updated_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return summaries


async def get_session(repos: Repositories, session_id: str) -> OpenCodeSessionDetail | None:
    return await repos.opencode_sessions.get(session_id)
