"""Secure subprocess and read-only system file execution engine.

Guarantees:
- shell=False at all times
- Only allow-listed CommandSpecs can be executed
- Fixed executable resolution against trusted system PATH
- Strict timeouts and output size caps
- Scoped privilege handling without ever modifying sudoers
"""

import asyncio
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from app.core.exceptions import CommandInjectionError
from app.security.allowlist import (
    CommandSpec,
    validate_command_id,
    validate_no_shell_metacharacters,
    validate_read_path,
)

TRUSTED_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
PERMISSION_DENIED_MARKERS = (
    "permission denied",
    "operation not permitted",
    "/dev/mem: permission denied",
    "you must be root",
    "sudo: a password is required",
)


@dataclass
class CommandExecutionResult:
    """Structured result of a secure system command execution."""

    command_id: str
    executable: str
    status: str  # success | missing_utility | permission_denied | timeout | error
    returncode: int | None = None
    stdout: str = ""
    stderr: str = ""
    duration_ms: float = 0.0
    error: str | None = None
    used_privilege_escalation: bool = False


class SecureCommandExecutor:
    """Executes only allow-listed read-only Linux inspection commands."""

    def __init__(
        self,
        default_timeout: float = 5.0,
        allow_sudo_noninteractive: bool = False,
    ) -> None:
        self.default_timeout = default_timeout
        self.allow_sudo_noninteractive = allow_sudo_noninteractive

    def resolve_executable(self, executable: str) -> str | None:
        """Resolve an executable from the trusted PATH."""
        validate_no_shell_metacharacters(executable)
        return shutil.which(executable, path=TRUSTED_PATH)

    async def execute(
        self,
        command_id: str,
        extra_args: tuple[str, ...] = (),
    ) -> CommandExecutionResult:
        """Execute an allow-listed command safely with shell=False."""
        spec: CommandSpec = validate_command_id(command_id)

        # Reject any unexpected extra arguments; inspection commands use fixed_args only.
        if extra_args:
            for arg in extra_args:
                validate_no_shell_metacharacters(arg)
            raise CommandInjectionError(
                f"Extra arguments are not permitted for command '{command_id}'."
            )

        resolved_bin = self.resolve_executable(spec.executable)
        if not resolved_bin:
            return CommandExecutionResult(
                command_id=command_id,
                executable=spec.executable,
                status="missing_utility",
                error=f"Utility '{spec.executable}' is not installed or not in trusted PATH.",
            )

        argv = [resolved_bin, *spec.fixed_args]
        result = await self._run_subprocess(spec, argv)

        # Scoped privilege handling: retry once via non-interactive sudo ONLY if
        # explicitly enabled and direct execution failed due to permissions.
        if (
            result.status == "permission_denied"
            and spec.requires_privilege
            and self.allow_sudo_noninteractive
            and not self._is_root()
        ):
            sudo_bin = self.resolve_executable("sudo")
            if sudo_bin:
                sudo_argv = [sudo_bin, "-n", resolved_bin, *spec.fixed_args]
                sudo_result = await self._run_subprocess(spec, sudo_argv)
                sudo_result.used_privilege_escalation = True
                return sudo_result

        return result

    async def read_system_file(self, path: str, max_bytes: int = 262_144) -> str | None:
        """Read an allow-listed /proc, /sys, or /etc/os-release file safely."""
        validated = validate_read_path(path)
        target = Path(validated)
        if not target.exists() or not target.is_file():
            return None
        try:
            data = target.read_bytes()[:max_bytes]
            return data.decode("utf-8", errors="replace")
        except PermissionError:
            return None
        except OSError:
            return None

    @staticmethod
    def _is_root() -> bool:
        geteuid = getattr(os, "geteuid", None)
        return bool(geteuid is not None and geteuid() == 0)

    async def _run_subprocess(
        self,
        spec: CommandSpec,
        argv: list[str],
    ) -> CommandExecutionResult:
        started = time.perf_counter()
        timeout = min(spec.timeout_seconds, self.default_timeout)

        # Minimal sanitized environment; never inherit arbitrary user shell state.
        safe_env = {
            "PATH": TRUSTED_PATH,
            "LC_ALL": "C",
            "LANG": "C",
        }

        try:
            proc = await asyncio.create_subprocess_exec(
                *argv,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=safe_env,
            )
            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=timeout,
                )
            except TimeoutError:
                proc.kill()
                await proc.wait()
                elapsed = (time.perf_counter() - started) * 1000
                return CommandExecutionResult(
                    command_id=spec.command_id,
                    executable=spec.executable,
                    status="timeout",
                    duration_ms=round(elapsed, 2),
                    error=f"Command '{spec.command_id}' timed out after {timeout:.1f}s.",
                )

            elapsed = (time.perf_counter() - started) * 1000
            stdout_text = stdout_bytes[: spec.max_output_bytes].decode("utf-8", errors="replace")
            stderr_text = stderr_bytes[: spec.max_output_bytes].decode("utf-8", errors="replace")

            if proc.returncode == 0:
                return CommandExecutionResult(
                    command_id=spec.command_id,
                    executable=spec.executable,
                    status="success",
                    returncode=0,
                    stdout=stdout_text,
                    stderr=stderr_text,
                    duration_ms=round(elapsed, 2),
                )

            lower_err = stderr_text.lower()
            if any(marker in lower_err for marker in PERMISSION_DENIED_MARKERS):
                return CommandExecutionResult(
                    command_id=spec.command_id,
                    executable=spec.executable,
                    status="permission_denied",
                    returncode=proc.returncode,
                    stdout=stdout_text,
                    stderr=stderr_text,
                    duration_ms=round(elapsed, 2),
                    error=(
                        f"Insufficient permissions to run '{spec.executable}'. "
                        "Scoped read-only privileges (e.g. CAP_SYS_RAWIO or non-interactive sudo) "
                        "are required."
                    ),
                )

            return CommandExecutionResult(
                command_id=spec.command_id,
                executable=spec.executable,
                status="error",
                returncode=proc.returncode,
                stdout=stdout_text,
                stderr=stderr_text,
                duration_ms=round(elapsed, 2),
                error=stderr_text.strip() or f"Command exited with code {proc.returncode}.",
            )
        except FileNotFoundError:
            elapsed = (time.perf_counter() - started) * 1000
            return CommandExecutionResult(
                command_id=spec.command_id,
                executable=spec.executable,
                status="missing_utility",
                duration_ms=round(elapsed, 2),
                error=f"Utility '{spec.executable}' not found.",
            )
        except OSError as exc:
            elapsed = (time.perf_counter() - started) * 1000
            return CommandExecutionResult(
                command_id=spec.command_id,
                executable=spec.executable,
                status="error",
                duration_ms=round(elapsed, 2),
                error=f"OS error executing '{spec.executable}': {exc}",
            )
