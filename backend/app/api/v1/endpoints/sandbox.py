from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.ids import new_id
from app.core.permissions import require_roles
from app.repositories import get_repositories
from app.schemas.sandbox import (
    SandboxPolicyCreate,
    SandboxPolicyDetail,
    SandboxPolicySummary,
)
from app.schemas.user import Role

router = APIRouter()
_admin = [Depends(require_roles(Role.system_admin))]


@router.get("", response_model=list[SandboxPolicySummary], summary="沙箱策略列表")
async def list_policies() -> list[SandboxPolicySummary]:
    policies = await get_repositories().sandbox.list()
    return [SandboxPolicySummary.model_validate(p, from_attributes=True) for p in policies]


@router.get("/{policy_id}", response_model=SandboxPolicyDetail, summary="沙箱策略详情")
async def get_policy(policy_id: str) -> SandboxPolicyDetail:
    policy = await get_repositories().sandbox.get(policy_id)
    if policy is None:
        raise HTTPException(status_code=404, detail="sandbox policy not found")
    return policy


def _from_create(policy_id: str, payload: SandboxPolicyCreate, used_by: int) -> SandboxPolicyDetail:
    return SandboxPolicyDetail(
        id=policy_id,
        name=payload.name,
        mode=payload.mode,
        public_access=payload.network.public_access,
        command_count=len(payload.command_whitelist),
        used_by_projects=used_by,
        network=payload.network,
        filesystem=payload.filesystem,
        resources=payload.resources,
        approval=payload.approval,
        command_whitelist=payload.command_whitelist,
    )


@router.post("", response_model=SandboxPolicyDetail, status_code=status.HTTP_201_CREATED, summary="创建沙箱策略", dependencies=_admin)
async def create_policy(payload: SandboxPolicyCreate) -> SandboxPolicyDetail:
    policy_id = new_id("sandbox")
    return await get_repositories().sandbox.add(_from_create(policy_id, payload, used_by=0))


@router.put("/{policy_id}", response_model=SandboxPolicyDetail, summary="更新沙箱策略", dependencies=_admin)
async def update_policy(policy_id: str, payload: SandboxPolicyCreate) -> SandboxPolicyDetail:
    repos = get_repositories()
    existing = await repos.sandbox.get(policy_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="sandbox policy not found")
    return await repos.sandbox.update(_from_create(policy_id, payload, used_by=existing.used_by_projects))
