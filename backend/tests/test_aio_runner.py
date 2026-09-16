"""aio_runner 适配层单元测试（不需要真实 AIO 容器 / httpx 网络）。"""

from __future__ import annotations

import httpx
import pytest

from app.core.config import settings
from app.services import aio_runner
from app.services.aio_runner import AioUnavailable


class _FakeResp:
    def __init__(self, status_code: int, json_data: object = None, text: str = "") -> None:
        self.status_code = status_code
        self._json = json_data
        self.text = text

    def json(self) -> object:
        if self._json is None:
            raise ValueError("no json")
        return self._json


class _FakeClient:
    """替身 httpx.AsyncClient：按预设响应/异常回放。"""

    def __init__(self, *, post=None, get=None, **_kw) -> None:
        self._post = post
        self._get = get

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def post(self, url, **kw):
        if isinstance(self._post, Exception):
            raise self._post
        return self._post

    async def get(self, url, **kw):
        if isinstance(self._get, Exception):
            raise self._get
        return self._get


def _patch_client(monkeypatch: pytest.MonkeyPatch, **kw) -> None:
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **k: _FakeClient(**kw))


async def test_available_false_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "aio_sandbox_enabled", False)
    assert await aio_runner.available() is False


async def test_available_true_on_2xx(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "aio_sandbox_enabled", True)
    _patch_client(monkeypatch, get=_FakeResp(200, {"ok": True}))
    assert await aio_runner.available() is True


async def test_available_false_on_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "aio_sandbox_enabled", True)
    _patch_client(monkeypatch, get=httpx.ConnectError("refused"))
    assert await aio_runner.available() is False


async def test_run_maps_command_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "aio_sandbox_enabled", True)
    _patch_client(
        monkeypatch,
        post=_FakeResp(200, {"exit_code": 0, "stdout": "12 passed", "stderr": ""}),
    )
    cr = await aio_runner.run("/tmp/ws", "pytest", timeout_seconds=30)
    assert cr.exit_code == 0 and "passed" in cr.stdout and cr.timed_out is False


async def test_run_nonzero_exit_returned(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "aio_sandbox_enabled", True)
    _patch_client(monkeypatch, post=_FakeResp(200, {"exitCode": 1, "stderr": "boom"}))
    cr = await aio_runner.run("/tmp/ws", "pytest", timeout_seconds=30)
    assert cr.exit_code == 1 and cr.stderr == "boom"


async def test_run_timeout_maps_124(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "aio_sandbox_enabled", True)
    _patch_client(monkeypatch, post=httpx.TimeoutException("slow"))
    cr = await aio_runner.run("/tmp/ws", "pytest", timeout_seconds=1)
    assert cr.exit_code == 124 and cr.timed_out is True


async def test_run_unreachable_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "aio_sandbox_enabled", True)
    _patch_client(monkeypatch, post=httpx.ConnectError("refused"))
    with pytest.raises(AioUnavailable):
        await aio_runner.run("/tmp/ws", "pytest", timeout_seconds=5)


async def test_run_5xx_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "aio_sandbox_enabled", True)
    _patch_client(monkeypatch, post=_FakeResp(503, text="unavailable"))
    with pytest.raises(AioUnavailable):
        await aio_runner.run("/tmp/ws", "pytest", timeout_seconds=5)
