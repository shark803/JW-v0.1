from datetime import datetime
from enum import Enum

from app.schemas.base import CamelModel


class AgentTaskStatus(str, Enum):
    """Agent 执行状态机（PRD §10.3）。"""

    # —— 协调模式（client-side 工作项，状态镜像 GitLab）——
    open = "Open"
    in_progress = "InProgress"
    in_review = "InReview"
    merged = "Merged"
    closed = "Closed"
    # —— 托管执行模式（平台容器内跑）——
    created = "Created"
    context_retrieving = "ContextRetrieving"
    planning = "Planning"
    waiting_for_plan_approval = "WaitingForPlanApproval"
    sandbox_preparing = "SandboxPreparing"
    editing = "Editing"
    testing = "Testing"
    fixing = "Fixing"
    diff_generated = "DiffGenerated"
    waiting_for_user_confirmation = "WaitingForUserConfirmation"
    pr_created = "PRCreated"
    patch_downloaded = "PatchDownloaded"
    rejected = "Rejected"
    failed = "Failed"


class TaskMode(str, Enum):
    """任务模式：协调（client-side，默认）/ 托管执行（平台容器）。"""

    coordination = "coordination"
    hosted = "hosted"


class PlanStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class ChangeType(str, Enum):
    added = "added"
    modified = "modified"
    deleted = "deleted"


class RiskLevel(str, Enum):
    low = "low"
    mid = "mid"
    high = "high"


class AgentTaskSummary(CamelModel):
    """任务列表项（PRD §10.1）。"""

    id: str
    project_id: str
    project_name: str
    type: str
    mode: TaskMode = TaskMode.coordination
    creator: str
    branch: str
    status: AgentTaskStatus
    environment_id: str
    created_at: datetime


class AgentTaskListItem(AgentTaskSummary):
    """任务列表项 + 针对当前用户的「待处理」标记（请求态计算，不入库）。"""

    actionable: bool = False


class ExecutionPlan(CamelModel):
    status: PlanStatus
    steps: list[str]


class LogEntry(CamelModel):
    time: str
    stage: str
    message: str
    exit_code: int | None = None


class ChangedFile(CamelModel):
    path: str
    change_type: ChangeType
    summary: str
    risk: RiskLevel
    diff: str


class TestResult(CamelModel):
    command: str
    status: str  # passed | failed | skipped
    duration_ms: int
    total: int
    failed: int


class PullRequest(CamelModel):
    created: bool
    branch: str
    title: str
    description: str
    reviewer: str
    target_branch: str
    url: str | None = None


class AuditEntry(CamelModel):
    time: str
    user: str
    event: str
    risk: RiskLevel


class MergeRequestInfo(CamelModel):
    """任务 work 分支对应的真实 GitLab MR 状态（实时拉取）。"""

    exists: bool = False
    iid: int | None = None
    state: str = "none"  # opened | merged | closed | none
    web_url: str | None = None
    title: str = ""
    source_branch: str = ""
    target_branch: str = ""
    merge_status: str | None = None
    approvals: str | None = None  # 如 "2/2"
    pipeline_status: str | None = None  # success | failed | running | ...
    pipeline_url: str | None = None


class TaskGitLabState(CamelModel):
    """任务的实时 GitLab 状态（协调模式据此镜像）。"""

    work_branch: str = ""
    target_branch: str = ""
    branch_exists: bool = False
    ahead: int = 0
    behind: int = 0
    commit_count: int = 0
    mr: MergeRequestInfo = MergeRequestInfo()
    pipeline_status: str | None = None
    pipeline_url: str | None = None
    derived_status: AgentTaskStatus = AgentTaskStatus.open
    changed_files: list[ChangedFile] = []


class AgentTaskDetail(AgentTaskSummary):
    """任务详情（PRD §10.2，承载全部 Tab 内容）。"""

    description: str
    sandbox_policy_id: str
    issue_ref: str | None = None
    constraints: str | None = None
    plan: ExecutionPlan
    logs: list[LogEntry]
    changed_files: list[ChangedFile]
    test_results: list[TestResult]
    pr: PullRequest
    audit: list[AuditEntry]


class AgentTaskCreate(CamelModel):
    """创建 Agent 任务（Web / OpenCode / CLI 共用，PRD §10）。"""

    project_id: str
    type: str = "bugfix"
    mode: TaskMode = TaskMode.coordination
    branch: str = "main"
    description: str
