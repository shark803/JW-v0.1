from app.schemas.base import CamelModel


class CurrentFile(CamelModel):
    """工作区当前打开的文件（供 AI 上下文感知）。"""

    path: str
    content: str = ""


class AskRequest(CamelModel):
    """开发者工作台问答请求（PRD §7.1）。"""

    project_id: str
    branch: str
    task_type: str
    question: str
    context_sources: list[str] = []
    collections: list[str] = []
    current_file: CurrentFile | None = None


class CodeCitation(CamelModel):
    path: str
    line_start: int
    line_end: int
    reason: str
    permission: str  # allowed | filtered


class DocCitation(CamelModel):
    title: str
    section: str
    url: str
    updated_at: str


class RelatedFile(CamelModel):
    path: str
    line_range: str
    reason: str
    permission: str  # allowed | filtered


class AskResponse(CamelModel):
    answer: str
    code_citations: list[CodeCitation]
    doc_citations: list[DocCitation]
    related_files: list[RelatedFile]
    # 回答来源：gateway=真实模型网关；demo=演示回退。前端据此提示用户，避免误以为「没连上」
    via: str = "demo"
    # 真实模式下的模型名称（取自网关配置的 chatModel）；演示模式为空
    model: str = ""
    # 回退到演示时的原因（未配置 / 调用失败详情）；真实模式为空
    notice: str = ""


class AgentConfigRequest(CamelModel):
    """生成本地 Agent（OpenCode / Pi）工作区配置请求。"""

    project_id: str


class OpenCodeWorkspace(CamelModel):
    """受治理的 OpenCode 工作区配置 + 启动信息（PAT 明文仅此次返回）。"""

    project_id: str
    project_name: str
    repo_url: str
    config: dict
    launch_command: str
    token: str
    default_serve_url: str
    platform_origin: str
    model: str


class PiSkillFile(CamelModel):
    path: str
    content: str


class PiWorkspace(CamelModel):
    """受治理的 Pi 工作区配置（无 MCP/serve；models.json + AGENTS.md + Skills）。"""

    project_id: str
    project_name: str
    repo_url: str
    install_command: str
    models_path: str
    models_json: dict
    agents_md: str
    skills: list[PiSkillFile]
    model: str
    token: str
    api_url: str
    launch_hint: str

