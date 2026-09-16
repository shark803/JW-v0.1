"""接口级角色权限矩阵（PRD §3.2）。

用法：在路由装饰器上挂 `dependencies=[Depends(require_roles(Role.project_admin))]`。
system_admin 隐式拥有全部权限。
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, HTTPException, status

from app.core.security import Principal, current_principal
from app.schemas.user import Role


def require_roles(*roles: Role) -> Callable[..., object]:
    allowed = {r.value for r in roles} | {Role.system_admin.value}

    async def _dep(principal: Principal = Depends(current_principal)) -> Principal:
        if principal.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="权限不足")
        return principal

    return _dep
