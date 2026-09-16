from fastapi import APIRouter, Depends

from app.api.v1.endpoints import (
    audit,
    auth,
    environments,
    knowledge,
    opencode,
    projects,
    sandbox,
    settings,
    skills,
    stats,
    tasks,
    tokens,
    users,
    workbench,
)
from app.core.security import current_principal

# 受保护路由统一注入鉴权依赖（auth_required=True 时无/无效令牌一律 401）；auth 路由不挂依赖。
_protected = [Depends(current_principal)]

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"], dependencies=_protected)
api_router.include_router(tasks.router, prefix="/tasks", tags=["agent-tasks"], dependencies=_protected)
api_router.include_router(workbench.router, prefix="/workbench", tags=["workbench"], dependencies=_protected)
api_router.include_router(opencode.router, prefix="/opencode", tags=["opencode"], dependencies=_protected)
api_router.include_router(environments.router, prefix="/environments", tags=["environments"], dependencies=_protected)
api_router.include_router(sandbox.router, prefix="/sandbox", tags=["sandbox"], dependencies=_protected)
api_router.include_router(knowledge.router, prefix="/knowledge", tags=["knowledge"], dependencies=_protected)
api_router.include_router(skills.router, prefix="/skills", tags=["skills"], dependencies=_protected)
api_router.include_router(audit.router, prefix="/audit", tags=["audit"], dependencies=_protected)
api_router.include_router(stats.router, prefix="/stats", tags=["stats"], dependencies=_protected)
api_router.include_router(settings.router, prefix="/settings", tags=["settings"], dependencies=_protected)
api_router.include_router(tokens.router, prefix="/tokens", tags=["tokens"], dependencies=_protected)
api_router.include_router(users.router, prefix="/users", tags=["users"], dependencies=_protected)
