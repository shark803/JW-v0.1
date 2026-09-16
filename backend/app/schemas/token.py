from datetime import datetime

from app.schemas.base import CamelModel


class AccessTokenPublic(CamelModel):
    """对外暴露的令牌元数据（不含密钥哈希）。"""

    id: str
    name: str
    owner: str
    scopes: list[str] = ["*"]
    created_at: datetime
    last_used_at: datetime | None = None
    revoked: bool = False


class AccessToken(AccessTokenPublic):
    """仓储中的完整记录：额外保存 secret_hash（sha256），仅服务端使用。"""

    secret_hash: str


class AccessTokenCreate(CamelModel):
    name: str
    owner: str | None = None  # 不填则归属当前签发者（接入 SSO 后即登录用户）
    scopes: list[str] = ["*"]


class AccessTokenCreated(AccessTokenPublic):
    """创建时返回一次明文令牌（形如 id.secret），之后不可再获取。"""

    token: str
