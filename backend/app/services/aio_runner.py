"""AIO Sandbox 执行适配层（agent-infra all-in-one 沙箱，PRD §9 扩展）。

沙箱策略 mode=aio_sandbox 时，build/test/lint 不再逐命令 `docker run`，而是发到**常驻的
AIO Sandbox 容器**（单容器捆绑 shell + 隔离 Python/Node 执行 + Jupyter + 文件 + MCP，
nginx 网关 :8080）经其 HTTP API 执行。返回与 sandbox_runner 同构的 CommandResult，
上层（白名单校验 / 审计 / diff）完全复用、无感。

文件流转（MVP）：假设 AIO 容器与后端**共享挂载** sandbox_workspace_root（见
deploy/aio-sandbox.yml 的 jw_sandbox_ws 卷），故 workspace 路径在 AIO 内直接可见，
无需逐文件上传。跨主机部署时再迭代为 file API 传输。

AIO 不可用（未部署 / 网关不通）时抛 AioUnavailable，由上层优雅报「沙箱不可用」，
绝不静默降级为宿主直跑。AIO 的 REST 字段以容器 /openapi.json 为准，本适配器对字段
缺失做防御性兜底。
"""

from __future__ import annotations

import asyncio

import httpx

from app.core.config import settings
from app.services.sandbox_runner import CommandResult, _tail

# AIO shell 执行端点（agent-infra sandbox：nginx 网关反代 shell 服务）
_SHELL_EXEC_PATH = "/v1/shell/exec"
# 健康探测：优先 sandbox 元信息端点，退回根路径
_HEALTH_PATHS = ("/v1/sandbox", "/health", "/")


class AioUnavailable(Exception):
    """AIO Sandbox 容器不可用（未部署 / 网关不通）时抛出。"""


def _base() -> str:
    return settings.aio_sandbox_url.rstrip("/")


async def available() -> bool:
    """探测 AIO 容器是否可用。异常/全部非 2xx 一律 False，不抛。"""
    if not settings.aio_sandbox_enabled:
        return False
    base = _base()
    try:
        async with httpx.AsyncClient(timeout=8, follow_redirects=True) as client:
            for path in _HEALTH_PATHS:
                try:
                    resp = await client.get(f"{base}{path}")
                except httpx.HTTPError:
                    continue
                if resp.status_code < 400:
                    return True
    except Exception:  # noqa: BLE001 - 探测不应让上层崩溃
        return False
    return False


def _extract(data: object) -> tuple[int, str, str]:
    """从 AIO 响应里防御性提取 (exit_code, stdout, stderr)，兼容常见字段命名。"""
    if not isinstance(data, dict):
        return 0, str(data or ""), ""
    # AIO 可能把结果包在 data/result 里
    payload = data.get("data") if isinstance(data.get("data"), dict) else data
    if not isinstance(payload, dict):
        payload = data
    exit_code = (
        payload.get("exit_code")
        if payload.get("exit_code") is not None
        else payload.get("exitCode", payload.get("returncode", payload.get("code", 0)))
    )
    try:
        exit_code = int(exit_code)
    except (TypeError, ValueError):
        exit_code = 0
    stdout = payload.get("stdout") or payload.get("output") or payload.get("stdout_output") or ""
    stderr = payload.get("stderr") or payload.get("error") or ""
    return exit_code, str(stdout), str(stderr)


async def run(
    workspace: str,
    command: str,
    *,
    timeout_seconds: int,
    cwd: str | None = None,
) -> CommandResult:
    """在 AIO 容器内执行一条命令（经 shell exec HTTP API），返回 CommandResult。

    workspace 为宿主路径；因与 AIO 共享挂载卷，容器内同路径可见，直接作为 cwd。
    AIO 不可用抛 AioUnavailable；命令本身非零退出正常返回（记入 exit_code）。超时 → 124。
    """
    base = _base()
    work_dir = cwd or workspace
    body = {"command": command, "cwd": work_dir, "timeout": timeout_seconds}

    loop = asyncio.get_event_loop()
    start = loop.time()
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds + 15, follow_redirects=True) as client:
            resp = await client.post(f"{base}{_SHELL_EXEC_PATH}", json=body)
    except httpx.TimeoutException:
        duration_ms = int((loop.time() - start) * 1000)
        return CommandResult(
            command=command, exit_code=124, stdout="", stderr="AIO 执行超时",
            duration_ms=duration_ms, timed_out=True,
        )
    except httpx.HTTPError as e:
        raise AioUnavailable(f"AIO Sandbox 不可达：{e}") from e

    duration_ms = int((loop.time() - start) * 1000)
    if resp.status_code >= 500:
        raise AioUnavailable(f"AIO Sandbox 返回 {resp.status_code}")
    try:
        data = resp.json()
    except ValueError:
        data = {"stdout": resp.text}
    exit_code, stdout, stderr = _extract(data)
    return CommandResult(
        command=command,
        exit_code=exit_code,
        stdout=_tail(stdout),
        stderr=_tail(stderr),
        duration_ms=duration_ms,
        timed_out=False,
    )
