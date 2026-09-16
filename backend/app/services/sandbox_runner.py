"""轻量沙箱 Docker 隔离原语（PRD §9）。

只负责「在临时容器里跑一条命令」这件不可信执行的事：`docker run --rm --network none`
+ CPU/内存/pids/超时限制 + 挂载 workspace + 用完即删。上层业务（clone、调模型改文件、
git commit/push、建 MR）留在受信任宿主侧，不进这里。

无 docker（守护进程不可用/无权限）时抛 SandboxUnavailable，由上层优雅报「沙箱不可用」，
绝不静默降级为宿主直跑。
"""

from __future__ import annotations

import asyncio
import shlex
from dataclasses import dataclass

from app.core.config import settings

# stdout/stderr 仅保留尾部摘要（脱敏，不落代码/日志全文，符合 PRD 审计约束）
_OUTPUT_TAIL = 4000


class SandboxUnavailable(Exception):
    """Docker 守护进程不可用或无权限时抛出。"""


@dataclass
class CommandResult:
    """一条沙箱命令的执行结果。"""

    command: str
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool = False


def base_command_of(command: str) -> str:
    """取命令首 token（用于命令白名单校验）。解析失败则退回按空格切分。"""
    try:
        parts = shlex.split(command)
    except ValueError:
        parts = command.strip().split()
    return parts[0] if parts else ""


def _tail(text: str) -> str:
    return text[-_OUTPUT_TAIL:] if len(text) > _OUTPUT_TAIL else text


async def _run_process(argv: list[str], timeout_seconds: int) -> tuple[int, bytes, bytes, bool]:
    """执行子进程，返回 (returncode, stdout, stderr, timed_out)。docker 缺失抛 SandboxUnavailable。"""
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError as e:
        raise SandboxUnavailable(f"未找到 docker 可执行文件：{settings.docker_bin}") from e

    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout_seconds)
        return proc.returncode or 0, out, err, False
    except asyncio.TimeoutError:
        proc.kill()
        try:
            out, err = await proc.communicate()
        except Exception:  # noqa: BLE001 - 清理阶段，尽力而为
            out, err = b"", b""
        return 124, out, err, True


async def docker_available() -> bool:
    """探测 docker 守护进程是否可用且当前进程有权限。非零/异常一律 False，不抛。"""
    try:
        code, _out, _err, _to = await _run_process(
            [settings.docker_bin, "version", "--format", "{{.Server.Version}}"],
            timeout_seconds=10,
        )
    except SandboxUnavailable:
        return False
    except Exception:  # noqa: BLE001 - 探测不应让上层崩溃
        return False
    return code == 0


async def run(
    image: str,
    workspace: str,
    command: str,
    *,
    cpus: int,
    memory_gb: int,
    pids_limit: int,
    timeout_seconds: int,
    network: str = "none",
) -> CommandResult:
    """在隔离容器中执行一条命令。

    组装 `docker run --rm --network none --cpus --memory --pids-limit --stop-timeout`，
    挂载 workspace 到 /workspace 并作为工作目录，用完即删（--rm）。
    docker 不可用抛 SandboxUnavailable；容器内命令本身的非零退出正常返回（记入 exit_code）。
    """
    argv = [
        settings.docker_bin,
        "run",
        "--rm",
        f"--network={network}",
        f"--cpus={cpus}",
        f"--memory={memory_gb}g",
        f"--pids-limit={pids_limit}",
        f"--stop-timeout={timeout_seconds}",
        "-v",
        f"{workspace}:/workspace",
        "-w",
        "/workspace",
        image,
        "sh",
        "-lc",
        command,
    ]

    loop = asyncio.get_event_loop()
    start = loop.time()
    code, out, err, timed_out = await _run_process(argv, timeout_seconds=timeout_seconds + 15)
    duration_ms = int((loop.time() - start) * 1000)

    return CommandResult(
        command=command,
        exit_code=code,
        stdout=_tail(out.decode("utf-8", "replace")),
        stderr=_tail(err.decode("utf-8", "replace")),
        duration_ms=duration_ms,
        timed_out=timed_out,
    )
