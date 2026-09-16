from fastapi import APIRouter, Depends

from app.core.http import upstream_error
from app.core.permissions import require_roles
from app.core.security import encrypt_secret, is_encrypted
from app.repositories import get_repositories
from app.schemas.settings import SystemSettings
from app.schemas.user import Role
from app.services import gateway_service, gitlab_service
from app.services.gateway_service import GatewayError
from app.services.gitlab_service import GitLabError

router = APIRouter()


def _redacted(s: SystemSettings) -> SystemSettings:
    """对外脱敏：不回传令牌/密钥明文，仅用 *_configured 表示是否已配置。"""
    out = s.model_copy(deep=True)
    out.code_platform.token_configured = bool(s.code_platform.token)
    out.code_platform.token = ""
    out.model_gateway.key_configured = bool(s.model_gateway.api_key)
    out.model_gateway.api_key = ""
    return out


def _merge_secret(incoming: str, current: str) -> str:
    """密钥合并：留空保持原值；明文则加密；密文原样保留。"""
    if not incoming:
        return current
    if is_encrypted(incoming):
        return incoming
    return encrypt_secret(incoming)


@router.get("", response_model=SystemSettings, summary="读取系统设置")
async def get_settings() -> SystemSettings:
    return _redacted(await get_repositories().settings.get())


@router.put(
    "",
    response_model=SystemSettings,
    summary="更新系统设置",
    dependencies=[Depends(require_roles(Role.system_admin))],
)
async def update_settings(payload: SystemSettings) -> SystemSettings:
    """更新平台级配置。代码平台令牌 / 模型网关密钥：留空保持原值，有值则加密存储。"""
    repos = get_repositories()
    current = await repos.settings.get()

    payload.code_platform.token = _merge_secret(
        payload.code_platform.token, current.code_platform.token
    )
    payload.model_gateway.api_key = _merge_secret(
        payload.model_gateway.api_key, current.model_gateway.api_key
    )

    saved = await repos.settings.set(payload)
    return _redacted(saved)


@router.post(
    "/code-platform/test",
    summary="测试代码平台连接（GitLab）",
    dependencies=[Depends(require_roles(Role.system_admin))],
)
async def test_code_platform() -> dict:
    """用已保存的（加密）令牌真实调用 GitLab，返回版本与当前用户。"""
    try:
        return await gitlab_service.test_connection(get_repositories())
    except GitLabError as e:
        raise upstream_error(e.status_code, e.message) from e


@router.post(
    "/model-gateway/test",
    summary="测试模型网关连接",
    dependencies=[Depends(require_roles(Role.system_admin))],
)
async def test_model_gateway() -> dict:
    """用已保存的（加密）密钥真实调用大模型网关，返回样例回复。"""
    try:
        return await gateway_service.test_connection(get_repositories())
    except GatewayError as e:
        raise upstream_error(e.status_code, e.message) from e


@router.get(
    "/code-platform/repos",
    summary="列出配置的 GitLab 仓库（新建项目选择用）",
    dependencies=[Depends(require_roles(Role.project_admin))],
)
async def list_code_platform_repos(search: str = "", limit: int = 20) -> list[dict]:
    """真实检索配置的 GitLab 仓库，供新建项目向导选择并绑定。"""
    try:
        return await gitlab_service.list_projects(get_repositories(), search=search, limit=limit)
    except GitLabError as e:
        raise upstream_error(e.status_code, e.message) from e
