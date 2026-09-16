"""ORM 表：统一「索引列 + JSON detail」结构。

实体完整内容存 data（PostgreSQL 上为 JSON；通用 JSON 类型可移植到其他方言）。
索引列仅用于 where 过滤。详见 app/repositories/sql.py。
"""

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ProjectORM(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), index=True, default="")
    data: Mapped[dict] = mapped_column(JSON)


class AgentTaskORM(Base):
    __tablename__ = "agent_tasks"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(64), index=True, default="")
    status: Mapped[str] = mapped_column(String(48), index=True, default="")
    data: Mapped[dict] = mapped_column(JSON)


class BuildEnvironmentORM(Base):
    __tablename__ = "build_environments"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)


class SandboxPolicyORM(Base):
    __tablename__ = "sandbox_policies"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)


class SkillORM(Base):
    __tablename__ = "skills"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)


class KnowledgeBindingORM(Base):
    __tablename__ = "knowledge_bindings"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(64), index=True, default="")
    collection_id: Mapped[str] = mapped_column(String(64), index=True, default="")
    data: Mapped[dict] = mapped_column(JSON)


class AuditEventORM(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project: Mapped[str] = mapped_column(String(128), index=True, default="")
    risk: Mapped[str] = mapped_column(String(16), index=True, default="")
    data: Mapped[dict] = mapped_column(JSON)


class SystemSettingsORM(Base):
    __tablename__ = "system_settings"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)


class AccessTokenORM(Base):
    __tablename__ = "access_tokens"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner: Mapped[str] = mapped_column(String(128), index=True, default="")
    data: Mapped[dict] = mapped_column(JSON)


class UserORM(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    username: Mapped[str] = mapped_column(String(128), index=True, default="")
    data: Mapped[dict] = mapped_column(JSON)


class OpenCodeSessionORM(Base):
    __tablename__ = "opencode_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    user: Mapped[str] = mapped_column(String(128), index=True, default="")
    source: Mapped[str] = mapped_column(String(32), index=True, default="")
    data: Mapped[dict] = mapped_column(JSON)

