"""execution_service 运行时路由测试：按沙箱 mode 分派 aio_runner / sandbox_runner。"""

from __future__ import annotations

import pytest

from app.schemas.sandbox import ResourceLimits, SandboxMode
from app.services import aio_runner, execution_service, sandbox_runner
from app.services.sandbox_runner import CommandResult


async def test_available_routes_by_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    async def fake_aio_available() -> bool:
        calls.append("aio")
        return True

    async def fake_docker_available() -> bool:
        calls.append("docker")
        return True

    monkeypatch.setattr(aio_runner, "available", fake_aio_available)
    monkeypatch.setattr(sandbox_runner, "docker_available", fake_docker_available)

    await execution_service._sandbox_available(SandboxMode.aio_sandbox)
    await execution_service._sandbox_available(SandboxMode.light_container)
    assert calls == ["aio", "docker"]


async def test_run_in_sandbox_routes_by_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    def _cr(tag: str) -> CommandResult:
        return CommandResult(command=tag, exit_code=0, stdout=tag, stderr="", duration_ms=1)

    async def fake_aio_run(workspace, command, *, timeout_seconds, cwd=None) -> CommandResult:
        return _cr("aio")

    async def fake_sandbox_run(image, workspace, command, **kw) -> CommandResult:
        return _cr("docker")

    monkeypatch.setattr(aio_runner, "run", fake_aio_run)
    monkeypatch.setattr(sandbox_runner, "run", fake_sandbox_run)
    res = ResourceLimits()

    aio = await execution_service._run_in_sandbox(
        SandboxMode.aio_sandbox, "img", "/tmp/ws", "pytest", res
    )
    docker = await execution_service._run_in_sandbox(
        SandboxMode.light_container, "img", "/tmp/ws", "pytest", res
    )
    assert aio.stdout == "aio" and docker.stdout == "docker"
