from enum import Enum

from app.schemas.base import CamelModel


class SandboxMode(str, Enum):
    light_container = "light_container"
    local_isolated = "local_isolated"
    k8s_job = "k8s_job"
    micro_vm = "micro_vm"
    aio_sandbox = "aio_sandbox"  # all-in-one 沙箱容器（agent-infra AIO Sandbox），经 HTTP API 执行


class NetworkPolicy(CamelModel):
    public_access: bool = False
    allow_internal_hosts: list[str] = []


class FilesystemPolicy(CamelModel):
    repo_readonly: bool = True
    workspace_writable: bool = True


class ResourceLimits(CamelModel):
    cpu: int = 4
    memory_gb: int = 8
    disk_gb: int = 20
    timeout_minutes: int = 30


class ApprovalPolicy(CamelModel):
    """人工确认阈值（PRD §9.4）。"""

    plan: bool = True
    non_whitelist_command: bool = True
    large_change: bool = True
    create_pr: bool = True
    max_changed_files: int = 10


class SandboxPolicySummary(CamelModel):
    """沙箱策略列表项。"""

    id: str
    name: str
    mode: SandboxMode
    public_access: bool
    command_count: int
    used_by_projects: int


class SandboxPolicyDetail(SandboxPolicySummary):
    network: NetworkPolicy
    filesystem: FilesystemPolicy
    resources: ResourceLimits
    approval: ApprovalPolicy
    command_whitelist: list[str]
    log_retention: str = "命令、退出码、stdout/stderr 摘要、Diff、测试结果（脱敏）"


class SandboxPolicyCreate(CamelModel):
    """创建/更新沙箱策略（PRD §9.4）。"""

    name: str
    mode: SandboxMode = SandboxMode.light_container
    network: NetworkPolicy = NetworkPolicy()
    filesystem: FilesystemPolicy = FilesystemPolicy()
    resources: ResourceLimits = ResourceLimits()
    approval: ApprovalPolicy = ApprovalPolicy()
    command_whitelist: list[str] = []
