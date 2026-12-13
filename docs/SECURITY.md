# Security Architecture

## Threat Model

An LLM-driven system assistant must assume that prompt injection or model hallucination could attempt to:
- Execute arbitrary Bash commands (`rm -rf`, `curl | sh`, reading `/etc/shadow`).
- Inject shell metacharacters (`;`, `&&`, `$(...)`, backticks, pipes) into tool parameters.
- Escalate privileges or modify `/etc/sudoers`.

## Controls Implemented

1. **Zero Shell Execution (`shell=False`)**:
   - `SecureCommandExecutor` exclusively uses `asyncio.create_subprocess_exec(*argv)` with a sanitized minimal environment (`PATH`, `LC_ALL=C`, `LANG=C`).
   - No shell binary (`sh`, `bash`, `zsh`) is present in `ALLOWED_COMMANDS`.
2. **Frozen Command Allow-List (`backend/app/security/allowlist.py`)**:
   - Every executable and its exact flags are defined in immutable `CommandSpec` entries.
   - Any unknown `command_id` raises `UnauthorizedToolError`.
   - Any unexpected `extra_args` raise `CommandInjectionError`.
3. **Read-Only Path Allow-List**:
   - File reads are restricted to `/proc/cpuinfo`, `/proc/meminfo`, `/proc/uptime`, `/etc/os-release`, `/usr/lib/os-release`, `/sys/block/<safe_dev>/queue/rotational`, and `/sys/class/dmi/id/<safe_field>`.
   - Path traversal (`..`) and shell metacharacters are rejected via `SecurityViolationError`.
4. **Scoped Privilege Handling**:
   - The application never runs as root by design and never modifies `/etc/sudoers`.
   - `dmidecode` is attempted unprivileged first (supporting `CAP_SYS_RAWIO` or group read permissions). Only if `ALLOW_SUDO_NONINTERACTIVE=true` is explicitly configured will `sudo -n` be attempted. Otherwise, `permission_denied` is returned transparently.
5. **Resource Limits**:
   - Subprocess execution is bounded by `COMMAND_TIMEOUT_SECONDS` (default 5s) and `max_output_bytes` (512 KiB).
