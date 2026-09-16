"""鉴权：个人访问令牌（PAT）的生成、校验与 FastAPI 依赖。

令牌形如 `{id}.{secret}`，id 为公开主键，库中仅存 sha256(secret)。
鉴权开关 settings.auth_required：False（默认）时无令牌返回默认 principal（保持 Web 现状），
True 时无效/缺失令牌一律 401。CLI / MCP 始终携带令牌。
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Header, HTTPException, status

from app.core.config import settings

TOKEN_ID_PREFIX = "jwpat_"
_DEFAULT_USER = "web"

# 密文前缀，便于识别「已加密」值并做幂等处理
_ENC_PREFIX = "enc::"


def _fernet() -> Fernet:
    """由 secret_key 派生对称密钥（生产请用足够随机的 SECRET_KEY 环境变量）。"""
    key = hashlib.sha256(settings.secret_key.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        return ""
    return _ENC_PREFIX + _fernet().encrypt(plaintext.encode()).decode()


def decrypt_secret(value: str) -> str:
    """解密；非密文（无前缀）原样返回，便于兼容历史明文/空值。"""
    if not value or not value.startswith(_ENC_PREFIX):
        return value or ""
    try:
        return _fernet().decrypt(value[len(_ENC_PREFIX) :].encode()).decode()
    except InvalidToken:
        return ""


def is_encrypted(value: str) -> bool:
    return bool(value) and value.startswith(_ENC_PREFIX)


@dataclass
class Principal:
    user: str
    scopes: list[str] = field(default_factory=lambda: ["*"])
    token_id: str | None = None
    role: str | None = None


def hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def hash_password(password: str, *, iterations: int = 200_000) -> str:
    """PBKDF2-HMAC-SHA256（仅用标准库）。格式 pbkdf2$iter$salt$hash。"""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), iterations)
    return f"pbkdf2${iterations}${salt}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        _, iter_s, salt, expected = encoded.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iter_s))
        return secrets.compare_digest(digest.hex(), expected)
    except (ValueError, AttributeError):
        return False


def new_token() -> tuple[str, str, str]:
    """返回 (token_id, secret, full_token)。"""
    token_id = TOKEN_ID_PREFIX + secrets.token_hex(8)
    secret = secrets.token_hex(16)
    return token_id, secret, f"{token_id}.{secret}"


def _parse(raw: str) -> tuple[str, str] | None:
    raw = raw.strip()
    if raw.lower().startswith("bearer "):
        raw = raw[7:].strip()
    if "." not in raw:
        return None
    token_id, _, secret = raw.partition(".")
    if not token_id or not secret:
        return None
    return token_id, secret


async def current_principal(authorization: str | None = Header(default=None)) -> Principal:
    """解析 Authorization 头并校验令牌；按 auth_required 决定缺失令牌时的行为。"""
    # 延迟导入避免循环依赖（repositories → schemas → ...）
    from app.repositories import get_repositories

    if not authorization:
        if settings.auth_required:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="missing token")
        return Principal(user=_DEFAULT_USER)

    parsed = _parse(authorization)
    if parsed is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token format")
    token_id, secret = parsed

    repos = get_repositories()
    record = await repos.tokens.get(token_id)
    if (
        record is None
        or record.revoked
        or record.secret_hash != hash_secret(secret)
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid or revoked token")

    record.last_used_at = datetime.now(timezone.utc)
    await repos.tokens.update(record)

    # 解析角色（用于接口级权限矩阵，PRD §3.2）：按令牌归属用户名查角色
    role: str | None = None
    users = await repos.users.list(username=record.owner)
    if users:
        role = users[0].role.value if hasattr(users[0].role, "value") else str(users[0].role)
    return Principal(user=record.owner, scopes=record.scopes, token_id=record.id, role=role)


def resolve_source(default: str, header_value: str | None) -> str:
    """来源渠道：优先取客户端 X-JW-Source 头（opencode/pi/cli），否则用默认（web）。"""
    allowed = {"web", "opencode", "pi", "cli", "ide"}
    if header_value and header_value.lower() in allowed:
        return header_value.lower()
    return default


def _state_sig(message: str) -> str:
    import hmac

    return hmac.new(settings.secret_key.encode(), message.encode(), hashlib.sha256).hexdigest()[:16]


def make_state() -> str:
    """OIDC 防 CSRF state：nonce.ts.sig（HMAC 签名，无需服务端存储）。"""
    nonce = secrets.token_hex(8)
    ts = int(datetime.now(timezone.utc).timestamp())
    message = f"{nonce}.{ts}"
    return f"{message}.{_state_sig(message)}"


def verify_state(state: str, *, ttl_seconds: int = 600) -> bool:
    try:
        nonce, ts, sig = state.split(".")
    except ValueError:
        return False
    message = f"{nonce}.{ts}"
    if not secrets.compare_digest(sig, _state_sig(message)):
        return False
    age = int(datetime.now(timezone.utc).timestamp()) - int(ts)
    return 0 <= age <= ttl_seconds
