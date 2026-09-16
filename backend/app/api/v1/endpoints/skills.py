from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.ids import new_id
from app.core.permissions import require_roles
from app.repositories import get_repositories
from app.schemas.skill import (
    SkillDetail,
    SkillImport,
    SkillLifecycle,
    SkillSecurity,
    SkillSummary,
)
from app.schemas.user import Role

router = APIRouter()
_admin = [Depends(require_roles(Role.system_admin))]


@router.get("", response_model=list[SkillSummary], summary="Skill 列表")
async def list_skills() -> list[SkillSummary]:
    skills = await get_repositories().skills.list()
    return [SkillSummary.model_validate(s, from_attributes=True) for s in skills]


@router.get("/{skill_id}", response_model=SkillDetail, summary="Skill 详情")
async def get_skill(skill_id: str) -> SkillDetail:
    skill = await get_repositories().skills.get(skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail="skill not found")
    return skill


@router.post("", response_model=SkillDetail, status_code=status.HTTP_201_CREATED, summary="导入 Skill", dependencies=_admin)
async def import_skill(payload: SkillImport) -> SkillDetail:
    """导入 Skill 包（PRD §16.2）。校验 manifest 后进入测试中状态。"""
    repos = get_repositories()
    existing = await repos.skills.list()
    if any(s.name == payload.name and s.version == payload.version for s in existing):
        raise HTTPException(status_code=409, detail="skill name+version already exists")
    skill_id = new_id("skill")
    skill = SkillDetail(
        id=skill_id,
        name=payload.name,
        type=payload.type,
        language=payload.language,
        version=payload.version,
        status=SkillLifecycle.testing,
        risk=payload.risk,
        used_by_projects=0,
        source=payload.source,
        framework=payload.framework,
        description=payload.description,
        required_tools=payload.required_tools,
        required_context=[],
        default_commands={},
        output_contract=["execution_plan", "code_diff", "test_result"],
        security=SkillSecurity(),
        created_at=datetime.now(timezone.utc),
    )
    return await repos.skills.add(skill)


@router.post("/{skill_id}/publish", response_model=SkillDetail, summary="发布 Skill", dependencies=_admin)
async def publish_skill(skill_id: str) -> SkillDetail:
    """发布 Skill（PRD §16.4）。仅 published 状态可被项目绑定。"""
    repos = get_repositories()
    skill = await repos.skills.get(skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail="skill not found")
    if skill.status not in (SkillLifecycle.draft, SkillLifecycle.testing):
        raise HTTPException(status_code=409, detail="only draft/testing skill can be published")
    skill.status = SkillLifecycle.published
    return await repos.skills.update(skill)


@router.post("/{skill_id}/deprecate", response_model=SkillDetail, summary="废弃 Skill", dependencies=_admin)
async def deprecate_skill(skill_id: str) -> SkillDetail:
    repos = get_repositories()
    skill = await repos.skills.get(skill_id)
    if skill is None:
        raise HTTPException(status_code=404, detail="skill not found")
    skill.status = SkillLifecycle.deprecated
    return await repos.skills.update(skill)
