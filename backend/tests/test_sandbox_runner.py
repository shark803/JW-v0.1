"""sandbox_runner 隔离原语的单元测试（不需要真实 docker）。"""

from __future__ import annotations

import pytest

from app.core.config import settings
from app.services import sandbox_runner
from app.services.sandbox_runner import SandboxUnavailable


def test_base_command_of() -> None:
    assert sandbox_runner.base_command_of("mvn -o test") == "mvn"
    assert sandbox_runner.base_command_of("pnpm test --offline") == "pnpm"
    assert sandbox_runner.base_command_of("  ruff check .") == "ruff"
    assert sandbox_runner.base_command_of("") == ""


async def test_docker_available_returns_bool() -> None:
    """探测不应抛异常，只返回布尔。"""
    result = await sandbox_runner.docker_available()
    assert isinstance(result, bool)


async def test_run_missing_docker_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """docker 可执行文件不存在时抛 SandboxUnavailable。"""
    monkeypatch.setattr(settings, "docker_bin", "docker-not-exist-xyz")
    with pytest.raises(SandboxUnavailable):
        await sandbox_runner.run(
            "alpine",
            "/tmp/nonexistent-ws",
            "echo hi",
            cpus=1,
            memory_gb=1,
            pids_limit=64,
            timeout_seconds=5,
        )
