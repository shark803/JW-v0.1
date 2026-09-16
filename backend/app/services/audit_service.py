"""审计服务：受治理动作统一在此写审计事件（带来源渠道）。"""

from __future__ import annotations

import secrets
from datetime import datetime, timezone

from app.repositories import Repositories
from app.schemas.audit import AuditEvent, RiskLevel


async def record(
    repos: Repositories,
    *,
    source: str,
    user: str,
    project: str,
    event_type: str,
    risk: RiskLevel = RiskLevel.low,
    detail: str = "",
) -> AuditEvent:
    now = datetime.now(timezone.utc)
    event = AuditEvent(
        id=f"evt_{int(now.timestamp() * 1000)}{secrets.token_hex(3)}",  # 毫秒+随机，防并发主键冲突
        time=now,
        user=user,
        project=project,
        event_type=event_type,
        risk=risk,
        detail=detail,
        source=source,
    )
    await repos.audit.add(event)
    return event
