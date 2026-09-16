from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.base import CamelModel


class ProjectStatus(str, Enum):
    disabled = "disabled"
    gray = "gray"
    enabled = "enabled"
    stopped = "stopped"


class Project(BaseModel):
    """项目核心实体（PRD §12.1）。"""

    id: str
    name: str
    repo_url: str = Field(alias="repoUrl")
    default_branch: str = Field(default="main", alias="defaultBranch")
    owner: str
    team: str | None = None
    status: ProjectStatus = ProjectStatus.disabled
    # 项目级策略绑定：建任务（Web/OpenCode/CLI）统一使用，落实"同一项目同一策略"
    environment_id: str | None = Field(default=None, alias="environmentId")
    sandbox_policy_id: str | None = Field(default=None, alias="sandboxPolicyId")
    skill_ids: list[str] = Field(default_factory=list, alias="skillIds")
    created_at: datetime = Field(alias="createdAt")

    model_config = {"populate_by_name": True}


class ProjectCreate(BaseModel):
    """新建项目向导提交的最小必要字段。

    向导收集的完整配置（索引、知识库、AI 功能、Skill、沙箱等）后续映射到
    各自的配置表；此处仅落地 Project 主体（PRD §6.3）。
    """

    name: str = Field(min_length=1, max_length=128)
    key: str | None = Field(default=None, max_length=64, description="项目标识，全局唯一")
    repo_url: str = Field(alias="repoUrl", min_length=1)
    default_branch: str = Field(default="main", alias="defaultBranch")
    owner: str = Field(min_length=1)
    team: str | None = None
    # 启用方式：立即启用 / 灰度 / 暂不启用
    enable_mode: ProjectStatus = Field(default=ProjectStatus.gray, alias="enableMode")
    language: str | None = None  # 向导所选技术栈，用于按栈预置 Skills（未传 skill_ids 时生效）
    skill_ids: list[str] = Field(default_factory=list, alias="skillIds")

    model_config = {"populate_by_name": True}


class ProjectUpdate(BaseModel):
    """更新项目配置（PRD §6.4）。全部可选，仅覆盖传入的非 None 字段。"""

    name: str | None = Field(default=None, min_length=1, max_length=128)
    owner: str | None = None
    team: str | None = None
    default_branch: str | None = Field(default=None, alias="defaultBranch")
    status: ProjectStatus | None = None
    environment_id: str | None = Field(default=None, alias="environmentId")
    sandbox_policy_id: str | None = Field(default=None, alias="sandboxPolicyId")
    skill_ids: list[str] | None = Field(default=None, alias="skillIds")

    model_config = {"populate_by_name": True}


class ProjectCloneInfo(CamelModel):
    """本地克隆信息（含令牌的 HTTP 克隆地址，仅返回给已鉴权的调用者，用于本地 checkout）。"""

    project_id: str
    project_name: str
    path: str
    default_branch: str
    clone_url: str  # 含 oauth2:<token> 明文凭据
    base_url: str


