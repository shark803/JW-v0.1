from datetime import datetime
from enum import Enum

from app.schemas.base import CamelModel


class EnvLanguage(str, Enum):
    java = "java"
    node = "node"
    python = "python"
    go = "go"
    dotnet = "dotnet"
    cpp = "cpp"
    common = "common"


class EnvStatus(str, Enum):
    available = "available"
    verifying = "verifying"
    disabled = "disabled"
    error = "error"


class SecurityStatus(str, Enum):
    unscanned = "unscanned"
    scanned = "scanned"
    risky = "risky"
    blocked = "blocked"


class ResourceSource(str, Enum):
    image_registry = "image_registry"
    artifact_registry = "artifact_registry"
    local_upload = "local_upload"


class BuildEnvironmentSummary(CamelModel):
    """环境包列表项（PRD §8.4 / §12.3）。"""

    id: str
    name: str
    language: EnvLanguage
    version: str
    size: str
    status: EnvStatus
    security_status: SecurityStatus
    used_by_projects: int


class EnvCommands(CamelModel):
    build: str = ""
    test: str = ""
    lint: str = ""


class BuildEnvironmentDetail(BuildEnvironmentSummary):
    """环境包详情，含镜像/缓存/命令模板/安全元数据。"""

    source: ResourceSource
    image: str
    digest: str
    cache_path: str
    runtime: dict[str, str] = {}
    tools: dict[str, str] = {}
    commands: EnvCommands
    checks: list[str] = []  # checksum/signed/image_scan/dep_scan
    created_at: datetime


class BuildEnvironmentCreate(CamelModel):
    """注册环境包请求（PRD §8.5）。"""

    name: str
    language: EnvLanguage
    version: str
    source: ResourceSource = ResourceSource.image_registry
    image: str = ""
    digest: str = ""
    cache_path: str = ""
    commands: EnvCommands = EnvCommands()
    checks: list[str] = []
