from fastapi import APIRouter, Depends, Header

from app.core.permissions import require_roles
from app.core.security import Principal, current_principal, resolve_source
from app.repositories import get_repositories
from app.schemas.user import Role
from app.schemas.workbench import (
    AgentConfigRequest,
    AskRequest,
    AskResponse,
    OpenCodeWorkspace,
    PiWorkspace,
)
from app.services import opencode_service, pi_service, workbench_service

router = APIRouter()

_agent_roles = [Depends(require_roles(Role.developer, Role.project_admin, Role.reviewer))]


@router.post("/ask", response_model=AskResponse, summary="工作台代码问答")
async def ask(
    req: AskRequest,
    principal: Principal = Depends(current_principal),
    x_jw_source: str | None = Header(default=None, alias="X-JW-Source"),
) -> AskResponse:
    """代码问答（PRD §7.1）。受治理：携带身份、写审计、记录来源渠道。"""
    source = resolve_source("web", x_jw_source)
    return await workbench_service.ask(get_repositories(), principal, req, source)


@router.post(
    "/opencode/config",
    response_model=OpenCodeWorkspace,
    summary="生成受治理的 OpenCode 工作区配置",
    dependencies=_agent_roles,
)
async def opencode_config(
    req: AgentConfigRequest,
    principal: Principal = Depends(current_principal),
) -> OpenCodeWorkspace:
    """为项目生成 opencode.jsonc（挂平台 MCP + 模型网关 + 权限）与启动命令，并签发一次性 PAT。"""
    return await opencode_service.build_workspace(get_repositories(), principal, req.project_id)


@router.post(
    "/pi/config",
    response_model=PiWorkspace,
    summary="生成受治理的 Pi 工作区配置",
    dependencies=_agent_roles,
)
async def pi_config(
    req: AgentConfigRequest,
    principal: Principal = Depends(current_principal),
) -> PiWorkspace:
    """为项目生成 Pi 配置（models.json 走网关 + .pi/AGENTS.md 治理 + 绑定 Skills），并签发一次性 PAT。"""
    return await pi_service.build_workspace(get_repositories(), principal, req.project_id)
