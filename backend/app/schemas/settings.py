from app.schemas.base import CamelModel


class SsoSettings(CamelModel):
    """统一登录（PRD §2.2）。OIDC 端点可显式配置；留空则按 issuer 发现。"""

    protocol: str = "oidc"  # oidc | ldap | saml
    issuer_url: str = "https://sso.local"
    client_id: str = "jw-fde-platform"
    enabled: bool = False
    authorize_endpoint: str = ""
    token_endpoint: str = ""
    userinfo_endpoint: str = ""
    scopes: str = "openid profile email"


class CodePlatformConnector(CamelModel):
    """代码平台连接器（PRD §2.2）。

    token 字段在存储中保存**加密后**的访问令牌（enc:: 前缀）；
    对外 GET 时由端点脱敏为空串，仅用 token_configured 表示「是否已配置」。
    PUT 时 token 留空表示保持原令牌不变。
    """

    platform: str = "gitlab"  # gitlab | gitea | bitbucket | svn
    base_url: str = "https://git.local"
    token: str = ""
    token_configured: bool = False
    webhook_enabled: bool = True


class ModelGatewayRef(CamelModel):
    """模型网关引用（PRD §2.2）。

    api_key 存储中保存**加密后**的密钥（enc:: 前缀）；GET 由端点脱敏为空串，
    仅用 key_configured 表示是否已配置。protocol：openai | anthropic 兼容。
    """

    base_url: str = "https://gateway.local"
    protocol: str = "openai"  # openai | anthropic
    chat_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    api_key: str = ""
    key_configured: bool = False
    rerank_enabled: bool = True


class ArtifactRegistryConnector(CamelModel):
    """制品库连接器（PRD §2.2）。"""

    image_registry: str = "harbor.local"
    artifact_registry: str = "nexus.local"
    allow_hosts: list[str] = ["git.local", "nexus.local", "harbor.local", "docs.local"]


class PlatformParams(CamelModel):
    """平台参数。"""

    platform_name: str = "精卫 FDE平台"
    audit_retention_days: int = 90
    default_sandbox_timeout_minutes: int = 30
    allow_public_network: bool = False


class SystemSettings(CamelModel):
    sso: SsoSettings = SsoSettings()
    code_platform: CodePlatformConnector = CodePlatformConnector()
    model_gateway: ModelGatewayRef = ModelGatewayRef()
    artifact_registry: ArtifactRegistryConnector = ArtifactRegistryConnector()
    platform: PlatformParams = PlatformParams()
