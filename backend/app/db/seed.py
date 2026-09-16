"""后端无关的种子数据：所有实体样例的单一来源。

- 内存后端：应用启动时注入（见 app.main）。
- PostgreSQL：`python -m app.db.seed` 在迁移后注入一次（持久化）。
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from app.repositories import Repositories, get_repositories
from app.core.security import hash_password
from app.schemas.audit import AuditEvent
from app.schemas.environment import (
    BuildEnvironmentDetail,
    EnvCommands,
    EnvLanguage,
    EnvStatus,
    ResourceSource,
    SecurityStatus,
)
from app.schemas.knowledge import (
    BindingStatus,
    CitationStrategy,
    KnowledgeBindingDetail,
    RetrievalStrategy,
)
from app.schemas.project import Project, ProjectStatus
from app.schemas.sandbox import (
    ApprovalPolicy,
    FilesystemPolicy,
    NetworkPolicy,
    ResourceLimits,
    SandboxMode,
    SandboxPolicyDetail,
)
from app.schemas.skill import (
    SkillDetail,
    SkillLifecycle,
    SkillSecurity,
    SkillSource,
)
from app.schemas.task import (
    AgentTaskDetail,
    AgentTaskStatus,
    AuditEntry,
    ExecutionPlan,
    LogEntry,
    PlanStatus,
    PullRequest,
    RiskLevel,
    TaskMode,
)
from app.schemas.user import Role, User


def _projects() -> list[Project]:
    return [
        Project(
            id="proj_001",
            name="payment-service",
            repoUrl="git@git.local:pay/payment-service.git",
            defaultBranch="main",
            owner="zhangsan",
            team="payment",
            status=ProjectStatus.enabled,
            environmentId="env_java_maven_jdk17_132",
            sandboxPolicyId="sandbox_light_java",
            createdAt=datetime(2026, 6, 22, 10, 0, 0, tzinfo=timezone.utc),
        )
    ]


def _tasks() -> list[AgentTaskDetail]:
    """样例任务：协调模式为主（状态/变更由 GitLab 实时派生，不预置伪造字段）+ 一个托管执行样例。"""
    def _empty_pr(task_id: str, ttype: str, title: str, target: str, reviewer: str) -> PullRequest:
        return PullRequest(
            created=False,
            branch=f"ai/{ttype}-{task_id}",
            title=title,
            description=f"关联任务 {task_id}",
            reviewer=reviewer,
            target_branch=target,
        )

    return [
        # 协调模式：进行中（本机 OpenCode/Pi/VSCode 已产生带 JW-Task 的提交，GitLab 状态实时派生）
        AgentTaskDetail(
            id="task_1021",
            project_id="proj_001",
            project_name="payment-service",
            type="bugfix",
            mode=TaskMode.coordination,
            creator="zhangsan",
            branch="main",
            status=AgentTaskStatus.in_progress,
            environment_id="env_java_maven_jdk17_132",
            sandbox_policy_id="sandbox_light_java",
            created_at=datetime(2026, 6, 22, 10, 21, 0, tzinfo=timezone.utc),
            description="重复支付请求偶尔会生成两笔订单，定位幂等逻辑并修复。",
            issue_ref="ISSUE-1234",
            constraints="仅允许修改 payment 模块；不得改动数据库 schema。",
            plan=ExecutionPlan(status=PlanStatus.pending, steps=[]),
            logs=[
                LogEntry(time="10:21:03", stage="context", message="经 web 创建任务（协调模式）· 状态随 GitLab 提交/MR 演进", exit_code=0),
            ],
            changed_files=[],
            test_results=[],
            pr=_empty_pr("task_1021", "bugfix", "[AI] 修复重复支付请求幂等判断问题", "main", "lisi"),
            audit=[
                AuditEntry(time="10:21:03", user="zhangsan", event="创建 Agent 任务", risk=RiskLevel.mid),
            ],
        ),
        # 协调模式：待开工（尚无提交，状态 open）
        AgentTaskDetail(
            id="task_1022",
            project_id="proj_001",
            project_name="payment-service",
            type="unittest",
            mode=TaskMode.coordination,
            creator="lisi",
            branch="feature/refund",
            status=AgentTaskStatus.open,
            environment_id="env_java_maven_jdk17_132",
            sandbox_policy_id="sandbox_light_java",
            created_at=datetime(2026, 6, 23, 9, 5, 0, tzinfo=timezone.utc),
            description="为 RefundService 生成单元测试。",
            plan=ExecutionPlan(status=PlanStatus.pending, steps=[]),
            logs=[LogEntry(time="09:05:02", stage="context", message="经 web 创建任务（协调模式）", exit_code=0)],
            changed_files=[],
            test_results=[],
            pr=_empty_pr("task_1022", "unittest", "[AI] 补充 RefundService 单元测试", "feature/refund", "zhangsan"),
            audit=[AuditEntry(time="09:05:00", user="lisi", event="创建 Agent 任务", risk=RiskLevel.mid)],
        ),
        # 托管执行样例：计划待批准（execute/apply/patch 走平台容器；不预置伪造测试计数）
        AgentTaskDetail(
            id="task_1023",
            project_id="proj_001",
            project_name="payment-service",
            type="bugfix",
            mode=TaskMode.hosted,
            creator="zhangsan",
            branch="main",
            status=AgentTaskStatus.waiting_for_plan_approval,
            environment_id="env_java_maven_jdk17_132",
            sandbox_policy_id="sandbox_light_java",
            created_at=datetime(2026, 6, 24, 14, 0, 0, tzinfo=timezone.utc),
            description="修复退款金额四舍五入误差（平台托管执行演示）。",
            plan=ExecutionPlan(
                status=PlanStatus.pending,
                steps=["定位 RefundService.calculate", "改用 BigDecimal 精确计算", "运行 mvn -o test 验证", "产出 Diff 待确认"],
            ),
            logs=[LogEntry(time="14:00:01", stage="context", message="经 web 创建任务（托管执行）· 计划 via gateway", exit_code=0)],
            changed_files=[],
            test_results=[],
            pr=_empty_pr("task_1023", "bugfix", "[AI] 修复退款金额四舍五入误差", "main", "lisi"),
            audit=[AuditEntry(time="14:00:01", user="zhangsan", event="创建 Agent 任务", risk=RiskLevel.mid)],
        ),
    ]


def _environments() -> list[BuildEnvironmentDetail]:
    return [
        BuildEnvironmentDetail(
            id="env_java_maven_jdk17_132",
            name="java-maven-jdk17",
            language=EnvLanguage.java,
            version="1.3.2",
            size="1.2 GB",
            status=EnvStatus.available,
            security_status=SecurityStatus.scanned,
            used_by_projects=3,
            source=ResourceSource.image_registry,
            image="harbor.local/devai/java-maven:jdk17-1.3.2",
            digest="sha256:xxxx",
            cache_path="artifact://devai/maven-cache/2026.06",
            runtime={"jdk": "17"},
            tools={"maven": "3.9.6", "git": "2.43", "ripgrep": "14.1"},
            commands=EnvCommands(build="mvn -o clean package -DskipTests", test="mvn -o test", lint="mvn -o checkstyle:check"),
            checks=["checksum", "signed", "image_scan", "dep_scan"],
            created_at=datetime(2026, 6, 10, 9, 0, 0, tzinfo=timezone.utc),
        ),
        BuildEnvironmentDetail(
            id="env_node_pnpm_20_210",
            name="node-pnpm-20",
            language=EnvLanguage.node,
            version="2.1.0",
            size="680 MB",
            status=EnvStatus.available,
            security_status=SecurityStatus.scanned,
            used_by_projects=2,
            source=ResourceSource.image_registry,
            image="harbor.local/devai/node-pnpm:20-2.1.0",
            digest="sha256:yyyy",
            cache_path="artifact://devai/pnpm-store/2026.06",
            runtime={"node": "20"},
            tools={"pnpm": "9.7", "npm": "10.8", "git": "2.43"},
            commands=EnvCommands(build="pnpm -r build", test="pnpm test --offline", lint="pnpm lint"),
            checks=["checksum", "signed", "image_scan"],
            created_at=datetime(2026, 6, 12, 14, 0, 0, tzinfo=timezone.utc),
        ),
        BuildEnvironmentDetail(
            id="env_python_wheelhouse_311_105",
            name="python-wheelhouse-3.11",
            language=EnvLanguage.python,
            version="1.0.5",
            size="540 MB",
            status=EnvStatus.available,
            security_status=SecurityStatus.scanned,
            used_by_projects=1,
            source=ResourceSource.image_registry,
            image="harbor.local/devai/python-wheelhouse:3.11-1.0.5",
            digest="sha256:zzzz",
            cache_path="artifact://devai/wheelhouse/2026.06",
            runtime={"python": "3.11"},
            tools={"pip": "24.2", "pytest": "8.3", "ruff": "0.7"},
            commands=EnvCommands(build="pip install -e . || true", test="pytest", lint="ruff check ."),
            checks=["checksum"],
            created_at=datetime(2026, 6, 20, 11, 0, 0, tzinfo=timezone.utc),
        ),
    ]


def _sandbox() -> list[SandboxPolicyDetail]:
    return [
        SandboxPolicyDetail(
            id="sandbox_light_java",
            name="Java 轻量沙箱",
            mode=SandboxMode.light_container,
            public_access=False,
            command_count=9,
            used_by_projects=2,
            network=NetworkPolicy(public_access=False, allow_internal_hosts=["git.local", "nexus.local", "docs.local"]),
            filesystem=FilesystemPolicy(repo_readonly=True, workspace_writable=True),
            resources=ResourceLimits(cpu=4, memory_gb=8, disk_gb=20, timeout_minutes=30),
            approval=ApprovalPolicy(plan=True, non_whitelist_command=True, large_change=True, create_pr=True, max_changed_files=10),
            command_whitelist=["git", "rg", "find", "mvn", "gradle", "npm", "pnpm", "pytest", "go"],
        ),
        SandboxPolicyDetail(
            id="sandbox_light_node",
            name="Node.js 轻量沙箱",
            mode=SandboxMode.light_container,
            public_access=False,
            command_count=6,
            used_by_projects=1,
            network=NetworkPolicy(public_access=False, allow_internal_hosts=["git.local", "nexus.local"]),
            filesystem=FilesystemPolicy(repo_readonly=True, workspace_writable=True),
            resources=ResourceLimits(cpu=2, memory_gb=4, disk_gb=15, timeout_minutes=20),
            approval=ApprovalPolicy(max_changed_files=8),
            command_whitelist=["git", "rg", "find", "pnpm", "npm", "eslint"],
        ),
        SandboxPolicyDetail(
            id="sandbox_light_python",
            name="Python 轻量沙箱",
            mode=SandboxMode.light_container,
            public_access=False,
            command_count=9,
            used_by_projects=0,
            network=NetworkPolicy(public_access=False, allow_internal_hosts=["git.local", "nexus.local"]),
            filesystem=FilesystemPolicy(repo_readonly=True, workspace_writable=True),
            resources=ResourceLimits(cpu=2, memory_gb=4, disk_gb=15, timeout_minutes=20),
            approval=ApprovalPolicy(max_changed_files=10),
            command_whitelist=["git", "rg", "find", "python", "pip", "uv", "pytest", "ruff", "mypy"],
        ),
        SandboxPolicyDetail(
            id="sandbox_aio_python",
            name="Python AIO 沙箱（all-in-one）",
            mode=SandboxMode.aio_sandbox,
            public_access=False,
            command_count=9,
            used_by_projects=0,
            network=NetworkPolicy(public_access=False, allow_internal_hosts=["git.local", "nexus.local"]),
            filesystem=FilesystemPolicy(repo_readonly=True, workspace_writable=True),
            resources=ResourceLimits(cpu=2, memory_gb=4, disk_gb=15, timeout_minutes=20),
            approval=ApprovalPolicy(max_changed_files=10),
            command_whitelist=["git", "rg", "find", "python", "pip", "uv", "pytest", "ruff", "mypy"],
        ),
    ]


def _skills() -> list[SkillDetail]:
    return [
        SkillDetail(
            id="skill_java_spring_bugfix",
            name="java-spring-bugfix",
            type="coding-agent-skill",
            language="java",
            version="1.0.0",
            status=SkillLifecycle.published,
            risk=RiskLevel.high,
            used_by_projects=2,
            source=SkillSource.builtin,
            framework="spring-boot",
            description="定位并修复 Spring Boot 项目缺陷，输出 Diff、测试结果与风险说明。",
            required_tools=["git", "rg", "mvn"],
            required_context=["current_file", "related_symbols", "test_files", "bound_knowledge_base"],
            default_commands={"test": "mvn -o test", "lint": "mvn -o checkstyle:check"},
            output_contract=["execution_plan", "code_diff", "test_result", "risk_note"],
            security=SkillSecurity(allow_network=False, require_human_approval=True),
            created_at=datetime(2026, 5, 20, 9, 0, 0, tzinfo=timezone.utc),
        ),
        SkillDetail(
            id="skill_junit_unittest",
            name="junit-mockito-unittest",
            type="coding-agent-skill",
            language="java",
            version="1.1.0",
            status=SkillLifecycle.published,
            risk=RiskLevel.mid,
            used_by_projects=1,
            source=SkillSource.internal_repo,
            framework="junit5",
            description="为目标类/函数生成 JUnit5 + Mockito 单元测试。",
            required_tools=["git", "rg", "mvn"],
            required_context=["current_file", "related_symbols", "test_files"],
            default_commands={"test": "mvn -o test"},
            output_contract=["execution_plan", "code_diff", "test_result"],
            security=SkillSecurity(allow_network=False, require_human_approval=True),
            created_at=datetime(2026, 5, 28, 9, 0, 0, tzinfo=timezone.utc),
        ),
        SkillDetail(
            id="skill_secure_coding",
            name="secure-coding-review",
            type="coding-agent-skill",
            language="common",
            version="0.9.0",
            status=SkillLifecycle.testing,
            risk=RiskLevel.high,
            used_by_projects=0,
            source=SkillSource.offline_package,
            framework="",
            description="安全编码检查，需绑定安全规范文档集合。",
            required_tools=["git", "rg"],
            required_context=["current_file", "bound_knowledge_base"],
            default_commands={},
            output_contract=["execution_plan", "risk_note"],
            security=SkillSecurity(allow_network=False, require_human_approval=True),
            created_at=datetime(2026, 6, 18, 9, 0, 0, tzinfo=timezone.utc),
        ),
        # ---- Python 后端最佳实践 ----
        SkillDetail(
            id="skill_py_bugfix",
            name="python-bugfix",
            type="coding-agent-skill",
            language="python",
            version="1.0.0",
            status=SkillLifecycle.published,
            risk=RiskLevel.high,
            used_by_projects=0,
            source=SkillSource.builtin,
            framework="",
            description="定位并修复 Python 项目缺陷，最小化改动，输出 Diff、测试结果与风险说明。Use when fixing bugs in Python code.",
            required_tools=["git", "rg", "pytest"],
            required_context=["current_file", "related_symbols", "test_files"],
            default_commands={"test": "pytest -q", "lint": "ruff check ."},
            output_contract=["execution_plan", "code_diff", "test_result", "risk_note"],
            security=SkillSecurity(allow_network=False, require_human_approval=True),
            created_at=datetime(2026, 7, 1, 9, 0, 0, tzinfo=timezone.utc),
        ),
        SkillDetail(
            id="skill_pytest_unittest",
            name="pytest-unittest",
            type="coding-agent-skill",
            language="python",
            version="1.0.0",
            status=SkillLifecycle.published,
            risk=RiskLevel.mid,
            used_by_projects=0,
            source=SkillSource.builtin,
            framework="pytest",
            description="为目标模块/函数生成 pytest 单元测试（含边界与异常用例）。Use when writing Python unit tests.",
            required_tools=["git", "rg", "pytest"],
            required_context=["current_file", "related_symbols", "test_files"],
            default_commands={"test": "pytest -q"},
            output_contract=["execution_plan", "code_diff", "test_result"],
            security=SkillSecurity(allow_network=False, require_human_approval=True),
            created_at=datetime(2026, 7, 1, 9, 0, 0, tzinfo=timezone.utc),
        ),
        SkillDetail(
            id="skill_fastapi_endpoint",
            name="fastapi-endpoint",
            type="coding-agent-skill",
            language="python",
            version="1.0.0",
            status=SkillLifecycle.published,
            risk=RiskLevel.mid,
            used_by_projects=0,
            source=SkillSource.builtin,
            framework="fastapi",
            description="按仓库既有分层（endpoints/services/schemas）生成 FastAPI 接口与 Pydantic 契约。Use when adding FastAPI endpoints.",
            required_tools=["git", "rg", "pytest"],
            required_context=["current_file", "related_symbols"],
            default_commands={"test": "pytest -q"},
            output_contract=["execution_plan", "code_diff", "test_result"],
            security=SkillSecurity(allow_network=False, require_human_approval=True),
            created_at=datetime(2026, 7, 1, 9, 0, 0, tzinfo=timezone.utc),
        ),
        # ---- Vue 前端最佳实践 ----
        SkillDetail(
            id="skill_vue_component",
            name="vue-component-gen",
            type="coding-agent-skill",
            language="node",
            version="1.0.0",
            status=SkillLifecycle.published,
            risk=RiskLevel.mid,
            used_by_projects=0,
            source=SkillSource.builtin,
            framework="vue3",
            description="按 Vue 3 <script setup> + Composition API + Element Plus 生成/修改组件，遵循项目主题 token。Use when building Vue components.",
            required_tools=["git", "rg", "pnpm"],
            required_context=["current_file", "related_symbols"],
            default_commands={"lint": "pnpm lint", "build": "pnpm type-check"},
            output_contract=["execution_plan", "code_diff", "risk_note"],
            security=SkillSecurity(allow_network=False, require_human_approval=True),
            created_at=datetime(2026, 7, 2, 9, 0, 0, tzinfo=timezone.utc),
        ),
        SkillDetail(
            id="skill_vitest_unittest",
            name="vitest-unittest",
            type="coding-agent-skill",
            language="node",
            version="1.0.0",
            status=SkillLifecycle.published,
            risk=RiskLevel.mid,
            used_by_projects=0,
            source=SkillSource.builtin,
            framework="vitest",
            description="为 Vue 组件/组合式函数生成 Vitest 单元测试。Use when writing frontend unit tests.",
            required_tools=["git", "rg", "pnpm"],
            required_context=["current_file", "related_symbols", "test_files"],
            default_commands={"test": "pnpm test --run"},
            output_contract=["execution_plan", "code_diff", "test_result"],
            security=SkillSecurity(allow_network=False, require_human_approval=True),
            created_at=datetime(2026, 7, 2, 9, 0, 0, tzinfo=timezone.utc),
        ),
        SkillDetail(
            id="skill_frontend_review",
            name="frontend-review",
            type="coding-agent-skill",
            language="node",
            version="1.0.0",
            status=SkillLifecycle.published,
            risk=RiskLevel.mid,
            used_by_projects=0,
            source=SkillSource.builtin,
            framework="",
            description="前端代码 Review：可访问性、响应式、类型安全、主题 token 硬编码检查。Use when reviewing frontend changes.",
            required_tools=["git", "rg"],
            required_context=["current_file"],
            default_commands={},
            output_contract=["execution_plan", "risk_note"],
            security=SkillSecurity(allow_network=False, require_human_approval=True),
            created_at=datetime(2026, 7, 2, 9, 0, 0, tzinfo=timezone.utc),
        ),
        # ---- 通用基线 ----
        SkillDetail(
            id="skill_code_review",
            name="code-review",
            type="coding-agent-skill",
            language="common",
            version="1.0.0",
            status=SkillLifecycle.published,
            risk=RiskLevel.mid,
            used_by_projects=0,
            source=SkillSource.builtin,
            framework="",
            description="通用代码 Review：正确性、边界、错误处理、可读性，给出风险点与改进建议。Use when reviewing code changes.",
            required_tools=["git", "rg"],
            required_context=["current_file", "related_symbols"],
            default_commands={},
            output_contract=["execution_plan", "risk_note"],
            security=SkillSecurity(allow_network=False, require_human_approval=True),
            created_at=datetime(2026, 6, 20, 9, 0, 0, tzinfo=timezone.utc),
        ),
        SkillDetail(
            id="skill_pr_description",
            name="pr-description",
            type="coding-agent-skill",
            language="common",
            version="1.0.0",
            status=SkillLifecycle.published,
            risk=RiskLevel.low,
            used_by_projects=0,
            source=SkillSource.builtin,
            framework="",
            description="根据 Diff 生成规范的 PR/MR 描述（变更摘要、影响面、测试、回滚）。Use when opening a PR.",
            required_tools=["git"],
            required_context=["code_diff"],
            default_commands={},
            output_contract=["pr_description"],
            security=SkillSecurity(allow_network=False, require_human_approval=False),
            created_at=datetime(2026, 6, 20, 9, 0, 0, tzinfo=timezone.utc),
        ),
    ]


def _knowledge() -> list[KnowledgeBindingDetail]:
    return [
        KnowledgeBindingDetail(
            id="kb_bind_001",
            project_id="proj_001",
            connector_id="conn_api",
            connector_name="接口文档库",
            collection_id="col_payment_api",
            collection_name="payment-api",
            permission_mode="dual",
            status=BindingStatus.normal,
            last_verified_at=datetime(2026, 6, 22, 10, 0, 0, tzinfo=timezone.utc),
            retrieval=RetrievalStrategy(top_k=8, rerank=True, code_doc_weight="balanced"),
            citation=CitationStrategy(),
        ),
        KnowledgeBindingDetail(
            id="kb_bind_002",
            project_id="proj_001",
            connector_id="conn_rule",
            connector_name="研发规范库",
            collection_id="col_backend_rule",
            collection_name="backend-rule",
            permission_mode="inherit_kb",
            status=BindingStatus.normal,
            last_verified_at=datetime(2026, 6, 22, 10, 5, 0, tzinfo=timezone.utc),
            retrieval=RetrievalStrategy(top_k=6, rerank=True, code_doc_weight="doc"),
            citation=CitationStrategy(),
        ),
    ]


def _audit() -> list[AuditEvent]:
    from app.schemas.audit import RiskLevel as AuditRisk

    base = [
        ("evt_001", datetime(2026, 6, 23, 10, 21, 3), "zhangsan", "payment-service", "创建 Agent 任务", AuditRisk.mid, "bugfix · 重复支付幂等"),
        ("evt_002", datetime(2026, 6, 23, 10, 21, 25), "zhangsan", "payment-service", "命令执行", AuditRisk.mid, "mvn -o test · exit 0"),
        ("evt_003", datetime(2026, 6, 23, 10, 22, 10), "zhangsan", "payment-service", "生成 Diff", AuditRisk.high, "修改 2 个文件"),
        ("evt_004", datetime(2026, 6, 23, 10, 23, 20), "lisi", "crm", "访问敏感文件", AuditRisk.high, "config/prod/secret.yaml · 已拦截"),
        ("evt_005", datetime(2026, 6, 23, 10, 24, 0), "zhangsan", "payment-service", "文档知识库检索", AuditRisk.low, "payment-api · 命中 2 篇，过滤 1 篇"),
        ("evt_006", datetime(2026, 6, 23, 10, 25, 12), "wangwu", "order-service", "命令拦截", AuditRisk.high, "curl 非白名单命令 · 已阻断"),
    ]
    return [
        AuditEvent(
            id=eid,
            time=t.replace(tzinfo=timezone.utc),
            user=user,
            project=project,
            event_type=etype,
            risk=risk,
            detail=detail,
        )
        for eid, t, user, project, etype, risk, detail in base
    ]


def _users() -> list[User]:
    """演示用户（密码即用户名+123，如 admin/admin123）。生产应改密 / 接 SSO。"""
    rows = [
        ("user_admin", "admin", "系统管理员", Role.system_admin),
        ("user_zhangsan", "zhangsan", "张三（项目管理员）", Role.project_admin),
        ("user_lisi", "lisi", "李四（开发者）", Role.developer),
        ("user_wangwu", "wangwu", "王五（Reviewer）", Role.reviewer),
        ("user_auditor", "auditor", "审计员", Role.auditor),
    ]
    return [
        User(
            id=uid,
            username=username,
            display_name=display,
            role=role,
            disabled=False,
            password_hash=hash_password(f"{username}123"),
        )
        for uid, username, display, role in rows
    ]


async def seed_repositories(repos: Repositories) -> None:
    """将全部样例写入给定仓储（幂等：按 id upsert via update）。"""
    for u in _users():        await repos.users.update(u)
    for p in _projects():
        await repos.projects.update(p)
    for t in _tasks():
        await repos.tasks.update(t)
    for e in _environments():
        await repos.environments.update(e)
    for s in _sandbox():
        await repos.sandbox.update(s)
    for sk in _skills():
        await repos.skills.update(sk)
    for kb in _knowledge():
        await repos.knowledge.update(kb)
    for ev in _audit():
        await repos.audit.update(ev)


async def _main() -> None:
    repos = get_repositories()
    await seed_repositories(repos)
    print("seed done")


if __name__ == "__main__":
    asyncio.run(_main())
