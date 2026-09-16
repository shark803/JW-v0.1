from datetime import datetime
from enum import Enum

from app.schemas.base import CamelModel


class SkillLifecycle(str, Enum):
    """Skill 生命周期（PRD §16.4）。仅 published 可被项目绑定。"""

    draft = "draft"
    testing = "testing"
    published = "published"
    deprecated = "deprecated"
    archived = "archived"


class SkillSource(str, Enum):
    """导入来源（PRD §16.2）。"""

    builtin = "builtin"
    internal_repo = "internal_repo"
    offline_package = "offline_package"
    manual = "manual"


class RiskLevel(str, Enum):
    low = "low"
    mid = "mid"
    high = "high"


class SkillSummary(CamelModel):
    """Skill 列表项（PRD §16.8）。"""

    id: str
    name: str
    type: str
    language: str
    version: str
    status: SkillLifecycle
    risk: RiskLevel
    used_by_projects: int


class SkillSecurity(CamelModel):
    allow_network: bool = False
    require_human_approval: bool = True


class SkillDetail(SkillSummary):
    """Skill 详情，对应 manifest（PRD §16.3）。"""

    source: SkillSource
    framework: str = ""
    description: str = ""
    required_tools: list[str] = []
    required_context: list[str] = []
    default_commands: dict[str, str] = {}
    output_contract: list[str] = []
    security: SkillSecurity
    created_at: datetime


class SkillImport(CamelModel):
    """导入/注册 Skill（PRD §16.2）。导入后置为 testing，校验后发布。"""

    name: str
    type: str = "coding-agent-skill"
    language: str
    version: str
    source: SkillSource = SkillSource.internal_repo
    framework: str = ""
    description: str = ""
    required_tools: list[str] = []
    risk: RiskLevel = RiskLevel.mid
