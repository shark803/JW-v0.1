from fastapi import APIRouter, Depends, Query

from app.core.permissions import require_roles
from app.repositories import get_repositories
from app.schemas.audit import AuditPage, RiskLevel
from app.schemas.user import Role

router = APIRouter()


@router.get(
    "/events",
    response_model=AuditPage,
    summary="审计事件查询",
    dependencies=[Depends(require_roles(Role.project_admin, Role.auditor))],
)
async def list_events(
    project: str | None = Query(default=None),
    risk: RiskLevel | None = Query(default=None),
    source: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
) -> AuditPage:
    """审计事件查询，支持项目 / 风险 / 来源 / 关键词筛选（PRD §11.1 / §17.9）。"""
    items = await get_repositories().audit.list(
        project=project,
        risk=risk.value if risk else None,
    )
    if source:
        items = [e for e in items if e.source == source]
    if keyword:
        kw = keyword.lower()
        items = [e for e in items if kw in e.event_type.lower() or kw in e.detail.lower()]
    ordered = sorted(items, key=lambda e: e.time, reverse=True)
    return AuditPage(total=len(ordered), items=ordered)
