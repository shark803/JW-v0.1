"""执行服务：Agent 任务的真实执行编排（受治理 + 审计），对齐 PRD §9/§10。

边界（见项目记忆 agent-real-execution-isolation）：
- 受信任宿主侧：clone、调模型生成补丁并 `git apply`、`git diff` 产出变更、（apply 阶段的）commit/push。
- 不可信执行进容器：build/test/lint 一律经 sandbox_runner 在 `--network none` 的临时容器里跑。
- 无 docker：优雅报「沙箱不可用」，任务置 failed，绝不降级为宿主直跑。

Web / OpenCode / CLI 共用本编排，保证同一项目同一策略。
"""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse

from fastapi import HTTPException

from app.core.config import settings
from app.core.security import Principal, decrypt_secret
from app.repositories import Repositories
from app.schemas.audit import RiskLevel as AuditRisk
from app.schemas.environment import EnvLanguage
from app.schemas.task import (
    AgentTaskDetail,
    AgentTaskStatus,
    ChangedFile,
    ChangeType,
    LogEntry,
    PlanStatus,
    RiskLevel as FileRisk,
    TestResult,
)
from app.schemas.sandbox import SandboxMode
from app.services import audit_service, gateway_service
from app.services.gateway_service import GatewayError
from app.services import aio_runner, sandbox_runner
from app.services.aio_runner import AioUnavailable
from app.services.sandbox_runner import CommandResult, SandboxUnavailable

# 未绑定环境包时的语言默认镜像（内网通常用 harbor.local 的环境包镜像，此处仅兜底）
_DEFAULT_IMAGES: dict[EnvLanguage, str] = {
    EnvLanguage.java: "eclipse-temurin:17-jdk",
    EnvLanguage.node: "node:20-slim",
    EnvLanguage.python: "python:3.11-slim",
    EnvLanguage.go: "golang:1.22",
    EnvLanguage.dotnet: "mcr.microsoft.com/dotnet/sdk:8.0",
    EnvLanguage.cpp: "gcc:13",
    EnvLanguage.common: "debian:stable-slim",
}
_FALLBACK_IMAGE = "debian:stable-slim"


async def _sandbox_available(mode: SandboxMode) -> bool:
    """按沙箱模式探测对应运行时是否可用。"""
    if mode == SandboxMode.aio_sandbox:
        return await aio_runner.available()
    return await sandbox_runner.docker_available()


async def _run_in_sandbox(
    mode: SandboxMode, image: str, workspace: str, command: str, res
) -> CommandResult:
    """按沙箱模式分派命令执行；两种运行时返回同构 CommandResult。"""
    if mode == SandboxMode.aio_sandbox:
        return await aio_runner.run(
            workspace, command, timeout_seconds=res.timeout_minutes * 60
        )
    return await sandbox_runner.run(
        image, workspace, command,
        cpus=res.cpu, memory_gb=res.memory_gb,
        pids_limit=settings.sandbox_pids_limit,
        timeout_seconds=res.timeout_minutes * 60,
    )

_EDIT_SYSTEM = (
    "你是企业内网 AI Coding 平台的代码修改 Agent。根据任务描述与执行计划，对给定仓库做最小必要修改。"
    "严格只输出一个标准 unified diff（git 可 apply 的格式，路径用 a/ 和 b/ 前缀），"
    "不要输出任何解释、代码块围栏或多余文字。若无需改动则输出空内容。"
)


def _now_hms() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M:%S")


async def _run_host(*argv: str, cwd: str | None = None, timeout: int = 300) -> tuple[int, str, str]:
    """在受信任宿主侧执行命令（git/clone 等），返回 (code, stdout, stderr)。"""
    proc = await asyncio.create_subprocess_exec(
        *argv,
        cwd=cwd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        return 124, "", "命令超时"
    return proc.returncode or 0, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


async def _authenticated_repo_url(repos: Repositories, repo_url: str) -> str:
    """若代码平台是 GitLab 且为 http(s) 仓库，注入 oauth2 令牌用于 clone/push；否则原样返回。"""
    if not repo_url.startswith(("http://", "https://")):
        return repo_url
    try:
        cp = (await repos.settings.get()).code_platform
    except Exception:  # noqa: BLE001 - 无设置时按原样
        return repo_url
    if cp.platform != "gitlab" or not cp.token:
        return repo_url
    token = decrypt_secret(cp.token)
    if not token:
        return repo_url
    parts = urlparse(repo_url)
    netloc = f"oauth2:{token}@{parts.hostname}" + (f":{parts.port}" if parts.port else "")
    return urlunparse(parts._replace(netloc=netloc))


def workspace_path(task_id: str) -> str:
    """任务 workspace 的宿主路径（execute 覆盖写、apply 复用）。"""
    return os.path.join(settings.sandbox_workspace_root, task_id)


def _parse_diff(diff: str) -> list[ChangedFile]:
    """把 `git diff` 文本切成 ChangedFile 列表（按 diff --git 分块）。"""
    files: list[ChangedFile] = []
    if not diff.strip():
        return files
    blocks = diff.split("\ndiff --git ")
    for i, raw in enumerate(blocks):
        block = raw if i == 0 else "diff --git " + raw
        if not block.startswith("diff --git"):
            continue
        header = block.splitlines()[0]
        # "diff --git a/path b/path"
        path = header.split(" b/", 1)[-1].strip() if " b/" in header else header
        if block.count("new file mode") or "\nnew file mode" in block:
            change_type = ChangeType.added
        elif "deleted file mode" in block:
            change_type = ChangeType.deleted
        else:
            change_type = ChangeType.modified
        changed = sum(
            1
            for ln in block.splitlines()
            if (ln.startswith("+") and not ln.startswith("+++"))
            or (ln.startswith("-") and not ln.startswith("---"))
        )
        risk = FileRisk.low if "test" in path.lower() else FileRisk.mid
        files.append(
            ChangedFile(
                path=path,
                change_type=change_type,
                summary=f"变更 {changed} 行",
                risk=risk,
                diff=block,
            )
        )
    return files


async def _fail(
    repos: Repositories,
    task: AgentTaskDetail,
    message: str,
    *,
    source: str,
    user: str,
) -> AgentTaskDetail:
    """统一失败收尾：置 failed + 日志 + 审计（high）。"""
    task.status = AgentTaskStatus.failed
    task.logs.append(LogEntry(time=_now_hms(), stage="sandbox", message=message, exit_code=1))
    await repos.tasks.update(task)
    await audit_service.record(
        repos,
        source=source,
        user=user,
        project=task.project_name,
        event_type="执行失败",
        risk=AuditRisk.high,
        detail=message[:200],
    )
    return task


async def _apply_model_edits(
    repos: Repositories, task: AgentTaskDetail, workspace: str
) -> str:
    """调模型网关生成 unified diff 并 git apply 到 workspace。返回一句状态说明（供日志）。"""
    # 采样文件清单作为轻量上下文
    _code, files_out, _err = await _run_host("git", "ls-files", cwd=workspace, timeout=30)
    file_list = "\n".join(files_out.splitlines()[:40])
    plan_text = "\n".join(f"- {s}" for s in task.plan.steps)
    prompt = (
        f"任务类型：{task.type}\n任务描述：{task.description}\n"
        f"约束：{task.constraints or '无'}\n执行计划：\n{plan_text}\n\n"
        f"仓库文件（采样）：\n{file_list}\n\n请输出修改的 unified diff。"
    )
    try:
        text = await gateway_service.chat(
            repos, [{"role": "user", "content": prompt}], system=_EDIT_SYSTEM, max_tokens=4096
        )
    except GatewayError:
        return "未配置模型网关或调用失败，跳过自动改码，仅执行校验"

    # 去掉可能的 ``` 围栏
    patch = text.strip()
    if patch.startswith("```"):
        patch = patch.split("\n", 1)[-1]
        if patch.rstrip().endswith("```"):
            patch = patch.rstrip()[:-3]
    if not patch.strip():
        return "模型判断无需改动，仅执行校验"

    # 补丁写到 workspace 外，避免污染 git diff
    fd, patch_path = tempfile.mkstemp(suffix=".diff", prefix=f"{task.id}_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(patch if patch.endswith("\n") else patch + "\n")
        code, _o, _e = await _run_host(
            "git", "apply", "--whitespace=nowarn", patch_path, cwd=workspace, timeout=60
        )
        if code != 0:
            code, _o, _e = await _run_host(
                "git", "apply", "-3", "--whitespace=nowarn", patch_path, cwd=workspace, timeout=60
            )
        return "已应用模型生成的补丁" if code == 0 else "模型补丁无法应用，已跳过，仅执行校验"
    finally:
        try:
            os.unlink(patch_path)
        except OSError:
            pass


async def run_task(
    repos: Repositories,
    principal: Principal,
    task_id: str,
    source: str,
) -> AgentTaskDetail:
    """执行已批准计划的 Agent 任务：clone → 改码 → 沙箱 build/test/lint → 产出 Diff。"""
    task = await repos.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    if task.plan.status != PlanStatus.approved:
        raise HTTPException(status_code=409, detail="执行计划未批准")

    project = await repos.projects.get(task.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")

    # 解析环境包（镜像 + 命令）与沙箱策略（资源 + 白名单 + 阈值）
    env = await repos.environments.get(task.environment_id) if task.environment_id else None
    policy = await repos.sandbox.get(task.sandbox_policy_id) if task.sandbox_policy_id else None
    if env is not None:
        image = env.image or _DEFAULT_IMAGES.get(env.language, _FALLBACK_IMAGE)
        commands = [("build", env.commands.build), ("test", env.commands.test), ("lint", env.commands.lint)]
    else:
        image = _FALLBACK_IMAGE
        commands = [("test", "echo 'no environment bound'")]

    from app.schemas.sandbox import ApprovalPolicy, ResourceLimits

    res = policy.resources if policy else ResourceLimits()
    approval = policy.approval if policy else ApprovalPolicy()
    whitelist = policy.command_whitelist if policy else []
    mode = policy.mode if policy else SandboxMode.light_container

    # 先探测对应运行时——不可用则优雅失败，不降级宿主执行
    if not await _sandbox_available(mode):
        if mode == SandboxMode.aio_sandbox:
            msg = f"沙箱不可用：AIO Sandbox 容器未部署或不可达（{settings.aio_sandbox_url}）"
        else:
            msg = "沙箱不可用：Docker 守护进程不可用或无权限（需将后端用户加入 docker 组）"
        return await _fail(repos, task, msg, source=source, user=principal.user)

    workspace = workspace_path(task_id)
    try:
        # 1. 准备 workspace（宿主侧）
        task.status = AgentTaskStatus.sandbox_preparing
        if os.path.isdir(workspace):
            shutil.rmtree(workspace, ignore_errors=True)
        os.makedirs(settings.sandbox_workspace_root, exist_ok=True)
        task.logs.append(
            LogEntry(time=_now_hms(), stage="sandbox", message=f"创建临时 workspace · 镜像 {image}", exit_code=0)
        )
        await repos.tasks.update(task)

        # 2. clone（受信任宿主侧）
        auth_url = await _authenticated_repo_url(repos, project.repo_url)
        code, _o, err = await _run_host(
            "git", "clone", "--depth", "1", "--branch", task.branch, auth_url, workspace, timeout=300
        )
        if code != 0:
            return await _fail(
                repos, task, f"拉取仓库失败：{(err or '未知错误')[:160]}", source=source, user=principal.user
            )
        task.logs.append(
            LogEntry(time=_now_hms(), stage="git", message=f"拉取 {project.name}@{task.branch}", exit_code=0)
        )

        # 3. 改码（宿主侧调模型 + git apply）
        task.status = AgentTaskStatus.editing
        edit_note = await _apply_model_edits(repos, task, workspace)
        task.logs.append(LogEntry(time=_now_hms(), stage="edit", message=edit_note, exit_code=0))
        await repos.tasks.update(task)

        # 4. build/test/lint（不可信执行进容器）
        task.status = AgentTaskStatus.testing
        results: list[TestResult] = []
        for stage, cmd in commands:
            if not cmd.strip():
                continue
            base = sandbox_runner.base_command_of(cmd)
            if whitelist and base not in whitelist and approval.non_whitelist_command:
                task.logs.append(
                    LogEntry(time=_now_hms(), stage=stage, message=f"命令不在白名单，已阻断：{cmd}", exit_code=126)
                )
                await audit_service.record(
                    repos, source=source, user=principal.user, project=task.project_name,
                    event_type="阻断非白名单命令", risk=AuditRisk.high, detail=cmd[:160],
                )
                continue
            cr = await _run_in_sandbox(mode, image, workspace, cmd, res)
            status_str = "passed" if cr.exit_code == 0 else ("timeout" if cr.timed_out else "failed")
            results.append(
                TestResult(command=cmd, status=status_str, duration_ms=cr.duration_ms, total=0, failed=0)
            )
            task.logs.append(
                LogEntry(time=_now_hms(), stage=stage, message=f"{cmd}", exit_code=cr.exit_code)
            )
            await audit_service.record(
                repos, source=source, user=principal.user, project=task.project_name,
                event_type=f"沙箱执行命令（{stage}）", risk=AuditRisk.mid,
                detail=f"{cmd} · exit {cr.exit_code}",
            )
        task.test_results = results

        # 5. 产出 Diff（宿主侧）
        await _run_host("git", "add", "-A", cwd=workspace, timeout=60)
        _c, diff_out, _e = await _run_host("git", "diff", "--cached", cwd=workspace, timeout=60)
        changed = _parse_diff(diff_out)
        task.changed_files = changed

        if len(changed) > approval.max_changed_files and approval.large_change:
            task.logs.append(
                LogEntry(
                    time=_now_hms(), stage="diff",
                    message=f"变更文件数 {len(changed)} 超阈值 {approval.max_changed_files}，需人工确认",
                    exit_code=0,
                )
            )
            await audit_service.record(
                repos, source=source, user=principal.user, project=task.project_name,
                event_type="大变更待确认", risk=AuditRisk.high,
                detail=f"{len(changed)} 文件 > {approval.max_changed_files}",
            )

        task.logs.append(
            LogEntry(time=_now_hms(), stage="diff", message=f"生成 Diff（{len(changed)} 文件）", exit_code=0)
        )
        await audit_service.record(
            repos, source=source, user=principal.user, project=task.project_name,
            event_type=f"生成 Diff（{len(changed)} 文件）", risk=AuditRisk.high,
            detail=f"任务 {task.id}",
        )

        # 6. 终态：待用户确认交付
        task.status = AgentTaskStatus.diff_generated
        await repos.tasks.update(task)
        return task
    except (SandboxUnavailable, AioUnavailable):
        return await _fail(
            repos, task, "沙箱不可用：执行运行时不可用或无权限", source=source, user=principal.user
        )
    except Exception as e:  # noqa: BLE001 - 任何异常都归一到受控失败，避免半成品状态
        return await _fail(repos, task, f"执行异常：{str(e)[:160]}", source=source, user=principal.user)
