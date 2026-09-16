from fastapi import APIRouter, Depends, Header, HTTPException, Query

from app.core.security import Principal, current_principal, resolve_source
from app.repositories import get_repositories
from app.schemas.opencode import (
    MessageSyncBatch,
    OpenCodeSessionDetail,
    OpenCodeSessionSummary,
    SessionSyncBatch,
)
from app.services import opencode_sync_service

router = APIRouter()


def _source(header: str | None) -> str:
    return resolve_source("opencode", header)


@router.post("/sessions/sync", summary="同步 OpenCode 会话摘要（本机桥上报）")
async def sync_sessions(
    batch: SessionSyncBatch,
    principal: Principal = Depends(current_principal),
    x_jw_source: str | None = Header(default=None, alias="X-JW-Source"),
) -> dict:
    return await opencode_sync_service.sync_sessions(
        get_repositories(), principal, _source(x_jw_source), batch
    )


@router.post("/sessions/{session_id}/messages/sync", summary="同步 OpenCode 会话消息快照")
async def sync_messages(
    session_id: str,
    batch: MessageSyncBatch,
    principal: Principal = Depends(current_principal),
) -> dict:
    return await opencode_sync_service.sync_messages(
        get_repositories(), principal, session_id, batch
    )


@router.get("/sessions", response_model=list[OpenCodeSessionSummary], summary="已同步 OpenCode 会话列表")
async def list_sessions(
    project_id: str | None = None,
    source: str | None = None,
    task_id: str | None = Query(default=None, alias="taskId"),
) -> list[OpenCodeSessionSummary]:
    return await opencode_sync_service.list_sessions(
        get_repositories(), project_id=project_id, source=source, task_id=task_id
    )


@router.get("/sessions/{session_id}", response_model=OpenCodeSessionDetail, summary="已同步 OpenCode 会话详情")
async def get_session(session_id: str) -> OpenCodeSessionDetail:
    session = await opencode_sync_service.get_session(get_repositories(), session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    return session
