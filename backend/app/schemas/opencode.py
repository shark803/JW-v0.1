from datetime import datetime

from app.schemas.base import CamelModel


class OpenCodeMessageItem(CamelModel):
    """镜像的单条会话消息（脱敏：仅角色/文本/工具名）。"""

    role: str  # user | assistant
    text: str = ""
    tools: list[str] = []
    created_at: datetime | None = None


class OpenCodeSessionSummary(CamelModel):
    """本机 OpenCode 会话在平台侧的镜像摘要（PRD §11 集中治理）。"""

    id: str
    title: str = ""
    source: str = "opencode"  # web | vscode | cli | opencode
    user: str = ""
    project_id: str | None = None
    project_name: str | None = None
    task_id: str | None = None  # 绑定的平台任务（aic sync --task 落库；无则未关联）
    directory: str = ""
    model: str = ""
    message_count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None
    last_activity_at: datetime | None = None


class OpenCodeSessionDetail(OpenCodeSessionSummary):
    messages: list[OpenCodeMessageItem] = []


class SessionSyncBatch(CamelModel):
    """本机同步桥上报的会话摘要批次。"""

    sessions: list[OpenCodeSessionSummary] = []
    task_id: str | None = None  # 批次级绑定：给本批会话打平台任务关联


class MessageSyncBatch(CamelModel):
    """本机同步桥上报的某会话消息快照（覆盖写）。"""

    messages: list[OpenCodeMessageItem] = []
