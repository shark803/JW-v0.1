from fastapi import APIRouter

from app.repositories import get_repositories
from app.schemas.stats import (
    HomeAlert,
    MetricCard,
    MetricsResponse,
    NamedValue,
    OverviewCounts,
    OverviewResponse,
    RecentProject,
)
from app.schemas.task import AgentTaskStatus, AgentTaskSummary

router = APIRouter()

_PENDING_STATUSES = {
    AgentTaskStatus.waiting_for_plan_approval,
    AgentTaskStatus.waiting_for_user_confirmation,
}
_INDEX_BY_STATUS = {"enabled": "normal", "gray": "indexing", "disabled": "unconfigured", "stopped": "partial_failed"}
_SANDBOX_BY_STATUS = {"enabled": "normal", "gray": "normal", "disabled": "unconfigured", "stopped": "env_unavailable"}


@router.get("/overview", response_model=OverviewResponse, summary="首页工作台概览")
async def overview() -> OverviewResponse:
    """聚合首页概览（PRD §6.1）。从仓储读取项目与任务派生计数与列表。"""
    repos = get_repositories()
    projects = await repos.projects.list()
    tasks = await repos.tasks.list()

    pending = [t for t in tasks if t.status in _PENDING_STATUSES]
    abnormal = [p for p in projects if p.status.value == "stopped"]

    counts = OverviewCounts(
        my_projects=len(projects),
        ai_tasks=len(tasks),
        pending_approvals=len(pending),
        abnormal_projects=len(abnormal),
    )
    recent_projects = [
        RecentProject(
            id=p.id,
            name=p.name,
            ai_status=p.status.value,
            index_status=_INDEX_BY_STATUS.get(p.status.value, "normal"),
            sandbox_status=_SANDBOX_BY_STATUS.get(p.status.value, "normal"),
        )
        for p in projects[:5]
    ]
    my_tasks = [
        AgentTaskSummary.model_validate(t, from_attributes=True)
        for t in sorted(tasks, key=lambda t: t.created_at, reverse=True)[:5]
    ]
    alerts: list[HomeAlert] = [
        HomeAlert(level="warning", title=f"任务 {t.id} 待审批（{t.type}）", action="去审批", link=f"/tasks/{t.id}")
        for t in pending
    ]
    alerts.append(
        HomeAlert(
            level="info",
            title="环境包 python-wheelhouse-3.11 校验中",
            action="查看环境包",
            link="/environments",
        )
    )
    return OverviewResponse(counts=counts, recent_projects=recent_projects, my_tasks=my_tasks, alerts=alerts)


@router.get("/metrics", response_model=MetricsResponse, summary="统计分析指标")
async def metrics() -> MetricsResponse:
    """统计指标（PRD §11.3）。演示用聚合数据，部分计数从仓储派生。"""
    repos = get_repositories()
    projects = await repos.projects.list()
    tasks = await repos.tasks.list()

    platform = [
        MetricCard(key="projects", label="接入项目数", value=str(len(projects))),
        MetricCard(key="active_users", label="活跃用户数", value="12"),
        MetricCard(key="tasks", label="Agent 任务数", value=str(len(tasks))),
        MetricCard(key="task_success", label="任务成功率", value="86%"),
        MetricCard(key="sandbox_success", label="沙箱启动成功率", value="98%"),
    ]
    effect = [
        MetricCard(key="diff_adopt", label="Diff 采纳率", value="72%"),
        MetricCard(key="pr_merge", label="PR 合并率", value="64%"),
        MetricCard(key="test_pass", label="测试通过率", value="91%"),
        MetricCard(key="avg_duration", label="单任务平均耗时", value="3.2 min"),
    ]
    security = [
        MetricCard(key="secret_hit", label="敏感信息命中", value="5"),
        MetricCard(key="perm_block", label="越权访问阻断", value="3"),
        MetricCard(key="cmd_block", label="非白名单命令拦截", value="7"),
        MetricCard(key="net_block", label="外网访问拦截", value="2"),
    ]
    failure_reasons = [
        NamedValue(name="测试失败", value=14),
        NamedValue(name="上下文不足", value=9),
        NamedValue(name="构建失败", value=6),
        NamedValue(name="命令被拒", value=4),
        NamedValue(name="超时", value=3),
        NamedValue(name="权限不足", value=2),
    ]
    env_usage = [
        NamedValue(name="java-maven-jdk17", value=18),
        NamedValue(name="node-pnpm-20", value=11),
        NamedValue(name="python-wheelhouse-3.11", value=5),
    ]
    return MetricsResponse(
        platform=platform,
        effect=effect,
        security=security,
        failure_reasons=failure_reasons,
        env_usage=env_usage,
    )
