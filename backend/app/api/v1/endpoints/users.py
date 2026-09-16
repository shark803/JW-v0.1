from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.ids import new_id
from app.core.permissions import require_roles
from app.core.security import hash_password
from app.repositories import get_repositories
from app.schemas.user import (
    PasswordReset,
    Role,
    User,
    UserCreate,
    UserPublic,
    UserUpdate,
)

# 用户管理仅系统管理员可用（PRD §3.2）
router = APIRouter(dependencies=[Depends(require_roles(Role.system_admin))])


def _public(u: User) -> UserPublic:
    return UserPublic.model_validate(u, from_attributes=True)


@router.get("", response_model=list[UserPublic], summary="用户列表")
async def list_users() -> list[UserPublic]:
    users = await get_repositories().users.list()
    return [_public(u) for u in users]


@router.post("", response_model=UserPublic, status_code=status.HTTP_201_CREATED, summary="新建用户")
async def create_user(payload: UserCreate) -> UserPublic:
    repos = get_repositories()
    if await repos.users.list(username=payload.username):
        raise HTTPException(status_code=409, detail="用户名已存在")
    user = User(
        id=new_id("user"),
        username=payload.username,
        display_name=payload.display_name,
        role=payload.role,
        disabled=False,
        password_hash=hash_password(payload.password),
    )
    await repos.users.add(user)
    return _public(user)


@router.put("/{user_id}", response_model=UserPublic, summary="更新用户（显示名/角色/启停）")
async def update_user(user_id: str, payload: UserUpdate) -> UserPublic:
    repos = get_repositories()
    user = await repos.users.get(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if payload.display_name is not None:
        user.display_name = payload.display_name
    if payload.role is not None:
        user.role = payload.role
    if payload.disabled is not None:
        user.disabled = payload.disabled
    await repos.users.update(user)
    return _public(user)


@router.post("/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT, summary="重置密码")
async def reset_password(user_id: str, payload: PasswordReset) -> None:
    repos = get_repositories()
    user = await repos.users.get(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.password_hash = hash_password(payload.password)
    await repos.users.update(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除用户")
async def delete_user(user_id: str) -> None:
    repos = get_repositories()
    user = await repos.users.get(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    await repos.users.delete(user_id)
