from app.schemas.base import CamelModel
from app.schemas.task import AgentTaskSummary


class OverviewCounts(CamelModel):
    """首页顶部概览卡片（PRD §6.1）。"""

    my_projects: int
    ai_tasks: int
    pending_approvals: int
    abnormal_projects: int


class RecentProject(CamelModel):
    id: str
    name: str
    ai_status: str  # 项目 status：disabled/gray/enabled/stopped
    index_status: str  # normal/indexing/partial_failed/failed
    sandbox_status: str  # normal/unconfigured/env_unavailable


class AlertLevel:
    INFO = "info"
    WARNING = "warning"
    DANGER = "danger"


class HomeAlert(CamelModel):
    """异常提醒（PRD §6.1）。"""

    level: str  # info/warning/danger
    title: str
    action: str
    link: str  # 前端路由路径


class OverviewResponse(CamelModel):
    counts: OverviewCounts
    recent_projects: list[RecentProject]
    my_tasks: list[AgentTaskSummary]
    alerts: list[HomeAlert]


# ---- 统计分析（PRD §11.3） ----


class MetricCard(CamelModel):
    key: str
    label: str
    value: str


class NamedValue(CamelModel):
    name: str
    value: int


class MetricsResponse(CamelModel):
    """统计指标（平台级 + 效果 + 安全 + 失败原因分布）。"""

    platform: list[MetricCard]
    effect: list[MetricCard]
    security: list[MetricCard]
    failure_reasons: list[NamedValue]
    env_usage: list[NamedValue]

