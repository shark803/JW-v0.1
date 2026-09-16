"""仓储工厂：按 settings.storage_backend 组装一组实体仓储。

端点通过 get_repositories() 取得单例容器；内存与 PostgreSQL 实现共享同一接口，
切换 STORAGE_BACKEND=memory|postgres 即可换存储，端点无需改动。
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.core.config import settings
from app.models import store
from app.repositories.base import Repository, SingletonRepository
from app.repositories.memory import MemoryRepository, MemorySingletonRepository
from app.repositories.sql import SqlRepository, SqlSingletonRepository
from app.schemas.audit import AuditEvent
from app.schemas.environment import BuildEnvironmentDetail
from app.schemas.knowledge import KnowledgeBindingDetail
from app.schemas.opencode import OpenCodeSessionDetail
from app.schemas.project import Project
from app.schemas.sandbox import SandboxPolicyDetail
from app.schemas.settings import SystemSettings
from app.schemas.skill import SkillDetail
from app.schemas.task import AgentTaskDetail
from app.schemas.token import AccessToken
from app.schemas.user import User


@dataclass
class Repositories:
    projects: Repository[Project]
    tasks: Repository[AgentTaskDetail]
    environments: Repository[BuildEnvironmentDetail]
    sandbox: Repository[SandboxPolicyDetail]
    skills: Repository[SkillDetail]
    knowledge: Repository[KnowledgeBindingDetail]
    audit: Repository[AuditEvent]
    tokens: Repository[AccessToken]
    users: Repository[User]
    opencode_sessions: Repository[OpenCodeSessionDetail]
    settings: SingletonRepository[SystemSettings]


# (orm, model, index_cols) —— 索引列必须是 model 上的字段名
_SPEC: dict[str, tuple[type, type, list[str]]] = {
    "projects": (store.ProjectORM, Project, ["status"]),
    "tasks": (store.AgentTaskORM, AgentTaskDetail, ["project_id", "status"]),
    "environments": (store.BuildEnvironmentORM, BuildEnvironmentDetail, []),
    "sandbox": (store.SandboxPolicyORM, SandboxPolicyDetail, []),
    "skills": (store.SkillORM, SkillDetail, []),
    "knowledge": (store.KnowledgeBindingORM, KnowledgeBindingDetail, ["project_id", "collection_id"]),
    "audit": (store.AuditEventORM, AuditEvent, ["project", "risk"]),
    "tokens": (store.AccessTokenORM, AccessToken, ["owner"]),
    "users": (store.UserORM, User, ["username"]),
    "opencode_sessions": (store.OpenCodeSessionORM, OpenCodeSessionDetail, ["project_id", "user", "source"]),
}


def _build() -> Repositories:
    backend = settings.storage_backend.lower()
    if backend == "postgres":
        repos = {
            name: SqlRepository(orm, model, idx) for name, (orm, model, idx) in _SPEC.items()
        }
        settings_repo: SingletonRepository[SystemSettings] = SqlSingletonRepository(
            store.SystemSettingsORM, SystemSettings
        )
    elif backend == "memory":
        repos = {name: MemoryRepository() for name in _SPEC}
        settings_repo = MemorySingletonRepository(SystemSettings())
    else:
        raise ValueError(f"unknown storage_backend: {settings.storage_backend}")

    return Repositories(
        projects=repos["projects"],
        tasks=repos["tasks"],
        environments=repos["environments"],
        sandbox=repos["sandbox"],
        skills=repos["skills"],
        knowledge=repos["knowledge"],
        audit=repos["audit"],
        tokens=repos["tokens"],
        users=repos["users"],
        opencode_sessions=repos["opencode_sessions"],
        settings=settings_repo,
    )


@lru_cache
def get_repositories() -> Repositories:
    return _build()
