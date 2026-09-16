from datetime import datetime
from enum import Enum

from app.schemas.base import CamelModel


class RiskLevel(str, Enum):
    low = "low"
    mid = "mid"
    high = "high"


class AuditEvent(CamelModel):
    """审计事件（PRD §11.1）。source 标记来源渠道：web | opencode | cli。"""

    id: str
    time: datetime
    user: str
    project: str
    event_type: str
    risk: RiskLevel
    detail: str
    source: str = "web"


class AuditPage(CamelModel):
    total: int
    items: list[AuditEvent]
