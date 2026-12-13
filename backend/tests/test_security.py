"""Security tests for allow-list, command injection, path traversal, and timeouts."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.exceptions import (
    CommandInjectionError,
    SecurityViolationError,
    UnauthorizedToolError,
)
from app.security.allowlist import (
    ALLOWED_COMMANDS,
    validate_command_id,
    validate_no_shell_metacharacters,
    validate_read_path,
)
from app.security.executor import SecureCommandExecutor
from app.tools.hardware_tools import HardwareTools
from app.tools.registry import ToolRegistry
from tests.conftest import FakeExecutor


def test_allowlist_accepts_known_command():
    spec = validate_command_id("lscpu_json")
    assert spec.executable == "lscpu"
    assert spec.fixed_args == ("-J",)


def test_allowlist_rejects_unauthorized_command():
    with pytest.raises(UnauthorizedToolError):
        validate_command_id("rm_rf_root")
    with pytest.raises(UnauthorizedToolError):
        validate_command_id("bash")


@pytest.mark.parametrize(
    "payload",
    [
        "lscpu; cat /etc/shadow",
        "lscpu && whoami",
        "$(id)",
        "`uname -a`",
        "arg | grep foo",
        "arg > /tmp/out",
        "bad\ncommand",
    ],
)
def test_shell_metacharacters_rejected(payload: str):
    with pytest.raises(CommandInjectionError):
        validate_no_shell_metacharacters(payload)


@pytest.mark.parametrize(
    "bad_path",
    [
        "/etc/shadow",
        "/etc/passwd",
        "/proc/../etc/shadow",
        "/sys/block/../../etc/passwd",
        "/sys/block/sda;id/queue/rotational",
        "/tmp/arbitrary",
    ],
)
def test_read_path_rejects_traversal_and_unlisted_paths(bad_path: str):
    with pytest.raises(SecurityViolationError):
        validate_read_path(bad_path)


def test_read_path_accepts_valid_system_paths():
    assert validate_read_path("/proc/cpuinfo") == "/proc/cpuinfo"
    assert validate_read_path("/etc/os-release") == "/etc/os-release"
    assert (
        validate_read_path("/sys/block/nvme0n1/queue/rotational")
        == "/sys/block/nvme0n1/queue/rotational"
    )
    assert (
        validate_read_path("/sys/class/dmi/id/board_name")
        == "/sys/class/dmi/id/board_name"
    )


async def test_executor_rejects_extra_args_and_command_injection():
    executor = SecureCommandExecutor()
    with pytest.raises(CommandInjectionError):
        await executor.execute("lscpu_json", extra_args=("--help",))
    with pytest.raises(CommandInjectionError):
        await executor.execute("lscpu_json", extra_args=("; rm -rf /",))


async def test_executor_enforces_timeout_and_kills_process():
    executor = SecureCommandExecutor(default_timeout=0.05)

    fake_proc = AsyncMock()
    fake_proc.kill = MagicMock()
    fake_proc.wait = AsyncMock()

    async def slow_communicate():
        await asyncio.sleep(1.0)
        return b"", b""

    fake_proc.communicate = slow_communicate

    with (
        patch.object(executor, "resolve_executable", return_value="/usr/bin/lscpu"),
        patch("asyncio.create_subprocess_exec", return_value=fake_proc) as mock_exec,
    ):
        result = await executor.execute("lscpu_json")

    assert mock_exec.called
    assert result.status == "timeout"
    assert "timed out" in (result.error or "")


async def test_tool_registry_rejects_unauthorized_tools_and_params():
    tools = HardwareTools(FakeExecutor())  # type: ignore[arg-type]
    registry = ToolRegistry(tools)

    with pytest.raises(UnauthorizedToolError):
        await registry.execute_tool("run_bash_command")

    with pytest.raises(UnauthorizedToolError):
        await registry.execute_tool("get_cpu_info", arguments={"cmd": "whoami"})


def test_no_shell_command_in_allowlist_uses_shell_binary():
    for spec in ALLOWED_COMMANDS.values():
        assert spec.executable not in ("sh", "bash", "zsh", "dash", "cmd", "powershell")
