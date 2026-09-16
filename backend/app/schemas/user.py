from enum import Enum

from app.schemas.base import CamelModel


class Role(str, Enum):
    """用户角色（PRD §3.1）。"""

    system_admin = "system_admin"
    project_admin = "project_admin"
    developer = "developer"
    reviewer = "reviewer"
    auditor = "auditor"
    viewer = "viewer"


class UserPublic(CamelModel):
    """对外用户信息（不含密码哈希）。"""

    id: str
    username: str
    display_name: str
    role: Role
    disabled: bool = False


class User(UserPublic):
    """仓储中的完整记录：额外保存 password_hash。"""

    password_hash: str


class LoginRequest(CamelModel):
    username: str
    password: str


class LoginResponse(CamelModel):
    token: str
    user: UserPublic


class UserCreate(CamelModel):
    username: str
    display_name: str
    role: Role = Role.developer
    password: str


class UserUpdate(CamelModel):
    """更新用户：仅允许改显示名 / 角色 / 启停（不在此改密）。"""

    display_name: str | None = None
    role: Role | None = None
    disabled: bool | None = None


class PasswordReset(CamelModel):
    password: str
