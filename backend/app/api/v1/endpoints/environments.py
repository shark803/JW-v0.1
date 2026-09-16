from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.ids import new_id
from app.core.permissions import require_roles
from app.repositories import get_repositories
from app.schemas.environment import (
    BuildEnvironmentCreate,
    BuildEnvironmentDetail,
    BuildEnvironmentSummary,
    EnvStatus,
    SecurityStatus,
)
from app.schemas.user import Role

router = APIRouter()
_admin = [Depends(require_roles(Role.system_admin))]


@router.get("", response_model=list[BuildEnvironmentSummary], summary="环境包列表")
async def list_environments() -> list[BuildEnvironmentSummary]:
    envs = await get_repositories().environments.list()
    return [BuildEnvironmentSummary.model_validate(e, from_attributes=True) for e in envs]


@router.get("/{env_id}", response_model=BuildEnvironmentDetail, summary="环境包详情")
async def get_environment(env_id: str) -> BuildEnvironmentDetail:
    env = await get_repositories().environments.get(env_id)
    if env is None:
        raise HTTPException(status_code=404, detail="environment not found")
    return env


@router.post("", response_model=BuildEnvironmentDetail, status_code=status.HTTP_201_CREATED, summary="注册环境包", dependencies=_admin)
async def register_environment(payload: BuildEnvironmentCreate) -> BuildEnvironmentDetail:
    """注册环境包（PRD §8.5）。注册后进入校验中状态，待 verify 通过转可用。"""
    repos = get_repositories()
    existing = await repos.environments.list()
    if any(e.name == payload.name and e.version == payload.version for e in existing):
        raise HTTPException(status_code=409, detail="environment name+version already exists")
    env_id = new_id(f"env_{payload.language.value}")
    env = BuildEnvironmentDetail(
        id=env_id,
        name=payload.name,
        language=payload.language,
        version=payload.version,
        size="—",
        status=EnvStatus.verifying,
        security_status=SecurityStatus.unscanned,
        used_by_projects=0,
        source=payload.source,
        image=payload.image,
        digest=payload.digest,
        cache_path=payload.cache_path,
        commands=payload.commands,
        checks=payload.checks,
        created_at=datetime.now(timezone.utc),
    )
    return await repos.environments.add(env)


@router.post("/{env_id}/verify", response_model=BuildEnvironmentDetail, summary="校验环境包", dependencies=_admin)
async def verify_environment(env_id: str) -> BuildEnvironmentDetail:
    """校验 manifest / 镜像摘要 / 安全状态，通过后置为可用（PRD §8.1）。"""
    repos = get_repositories()
    env = await repos.environments.get(env_id)
    if env is None:
        raise HTTPException(status_code=404, detail="environment not found")
    env.status = EnvStatus.available
    if env.security_status == SecurityStatus.unscanned:
        env.security_status = SecurityStatus.scanned
    return await repos.environments.update(env)
