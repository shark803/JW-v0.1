from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置，从环境变量 / .env 读取（见 .env.example）。"""

    app_name: str = "精卫 FDE平台"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    # CORS：前端开发服务器地址，逗号分隔
    cors_origins: str = "http://localhost:5173"

    # 外部依赖（由既有产品提供，本平台仅引用）
    model_gateway_url: str = ""
    artifact_registry_url: str = ""

    # PostgreSQL（async 驱动 asyncpg）
    database_url: str = "postgresql+asyncpg://jw:jw@localhost:5432/jw_fde"
    db_echo: bool = False

    # 存储后端：memory | postgres（适配层据此选择实现，见 app/repositories）
    storage_backend: str = "memory"

    # 轻量沙箱（Agent 隔离执行，PRD §9）：build/test/lint 跑在临时 Docker 容器里
    docker_bin: str = "docker"                       # docker 可执行文件（后端用户需在 docker 组）
    sandbox_workspace_root: str = "/tmp/jw-sandbox"  # 宿主侧 workspace 根目录（clone / 改码 / diff）
    sandbox_pids_limit: int = 512                    # 容器进程数上限（防 fork 炸弹）

    # AIO Sandbox（all-in-one 沙箱容器，agent-infra）：沙箱策略 mode=aio_sandbox 时经此 HTTP 网关执行
    aio_sandbox_url: str = "http://localhost:8080"   # AIO 容器网关（nginx，:8080）
    aio_sandbox_enabled: bool = False                # 是否已部署 AIO 容器（未部署则该模式任务优雅失败）

    # 鉴权开关：False 时无令牌按默认用户放行（保持 Web 现状）；True 时缺失/无效令牌一律 401
    auth_required: bool = False

    # 会话/状态签名密钥（生产请用环境变量覆盖）
    secret_key: str = "dev-secret-change-me"

    # SSO / OIDC（密钥与回调走环境变量；issuer/client_id/端点在系统设置中配置）
    oidc_client_secret: str = ""
    oidc_redirect_uri: str = "http://localhost:8000/api/v1/auth/oidc/callback"
    oidc_default_role: str = "developer"
    frontend_url: str = "http://localhost:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        protected_namespaces=(),
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def sync_database_url(self) -> str:
        """Alembic 迁移使用同步驱动（psycopg2）。"""
        return self.database_url.replace("+asyncpg", "+psycopg2")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
