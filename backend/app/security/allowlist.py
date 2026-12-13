"""Strict command and read-only path allow-lists.

No arbitrary shell commands or dynamic executable paths are permitted.
Every system inspection command must be registered here with fixed arguments.
"""

import re
from dataclasses import dataclass

# Characters that must never appear in any argument or path segment.
FORBIDDEN_META_PATTERN = re.compile(r"[;|&$`><\n\r\x00\\]")
SAFE_DEVICE_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9._-]+$")
SAFE_DMI_FIELD_PATTERN = re.compile(
    r"^(board_vendor|board_name|board_version|sys_vendor|product_name|"
    r"bios_vendor|bios_version|bios_date)$"
)


@dataclass(frozen=True)
class CommandSpec:
    """Immutable specification of an allow-listed read-only system command."""

    command_id: str
    executable: str
    fixed_args: tuple[str, ...]
    requires_privilege: bool = False
    timeout_seconds: float = 5.0
    max_output_bytes: int = 512 * 1024  # 512 KiB
    description: str = ""


ALLOWED_COMMANDS: dict[str, CommandSpec] = {
    "lscpu_json": CommandSpec(
        command_id="lscpu_json",
        executable="lscpu",
        fixed_args=("-J",),
        description="Read CPU topology and capabilities in JSON format",
    ),
    "lscpu_text": CommandSpec(
        command_id="lscpu_text",
        executable="lscpu",
        fixed_args=(),
        description="Read CPU topology in key-value text format",
    ),
    "free_bytes": CommandSpec(
        command_id="free_bytes",
        executable="free",
        fixed_args=("-b",),
        description="Read RAM and swap usage in bytes",
    ),
    "lsblk_json": CommandSpec(
        command_id="lsblk_json",
        executable="lsblk",
        fixed_args=(
            "-J",
            "-b",
            "-o",
            "NAME,PATH,SIZE,TYPE,TRAN,ROTA,RM,MODEL,SERIAL,MOUNTPOINTS,FSTYPE",
        ),
        description="Read block devices in JSON format",
    ),
    "lspci_verbose": CommandSpec(
        command_id="lspci_verbose",
        executable="lspci",
        fixed_args=("-vmm", "-nn"),
        description="Read PCI devices in machine-readable format",
    ),
    "nvidia_smi_query": CommandSpec(
        command_id="nvidia_smi_query",
        executable="nvidia-smi",
        fixed_args=(
            "--query-gpu=name,driver_version,memory.total,memory.used,temperature.gpu,utilization.gpu",
            "--format=csv,noheader,nounits",
        ),
        description="Read NVIDIA GPU metrics",
    ),
    "dmidecode_memory": CommandSpec(
        command_id="dmidecode_memory",
        executable="dmidecode",
        fixed_args=("-t", "memory"),
        requires_privilege=True,
        description="Read physical memory array and DIMM slot topology",
    ),
    "dmidecode_baseboard": CommandSpec(
        command_id="dmidecode_baseboard",
        executable="dmidecode",
        fixed_args=("-t", "baseboard"),
        requires_privilege=True,
        description="Read motherboard manufacturer and product details",
    ),
    "dmidecode_bios": CommandSpec(
        command_id="dmidecode_bios",
        executable="dmidecode",
        fixed_args=("-t", "bios"),
        requires_privilege=True,
        description="Read BIOS vendor, version, and release date",
    ),
    "dmidecode_system": CommandSpec(
        command_id="dmidecode_system",
        executable="dmidecode",
        fixed_args=("-t", "system"),
        requires_privilege=True,
        description="Read system manufacturer and product model",
    ),
    "uname_all": CommandSpec(
        command_id="uname_all",
        executable="uname",
        fixed_args=("-s", "-r", "-v", "-m", "-n"),
        description="Read kernel name, release, version, machine, and nodename",
    ),
}

ALLOWED_EXACT_READ_PATHS: frozenset[str] = frozenset(
    {
        "/proc/cpuinfo",
        "/proc/meminfo",
        "/proc/uptime",
        "/etc/os-release",
        "/usr/lib/os-release",
    }
)


def validate_command_id(command_id: str) -> CommandSpec:
    """Return CommandSpec if command_id is allow-listed, else raise."""
    from app.core.exceptions import UnauthorizedToolError

    spec = ALLOWED_COMMANDS.get(command_id)
    if spec is None:
        raise UnauthorizedToolError(f"Command '{command_id}' is not in the security allow-list.")
    return spec


def validate_no_shell_metacharacters(value: str) -> None:
    """Reject any shell metacharacters or control bytes."""
    from app.core.exceptions import CommandInjectionError

    if FORBIDDEN_META_PATTERN.search(value):
        raise CommandInjectionError("Disallowed characters detected in input.")


def validate_read_path(path: str) -> str:
    """Validate that a file read target is an allow-listed read-only system path."""
    from app.core.exceptions import SecurityViolationError

    validate_no_shell_metacharacters(path)

    if ".." in path.split("/"):
        raise SecurityViolationError(f"Path traversal rejected: {path}")

    if path in ALLOWED_EXACT_READ_PATHS:
        return path

    # /sys/block/<dev>/queue/rotational
    sys_block_prefix = "/sys/block/"
    sys_block_suffix = "/queue/rotational"
    if path.startswith(sys_block_prefix) and path.endswith(sys_block_suffix):
        dev = path[len(sys_block_prefix) : -len(sys_block_suffix)]
        if SAFE_DEVICE_NAME_PATTERN.match(dev):
            return path

    # /sys/class/dmi/id/<field>
    dmi_prefix = "/sys/class/dmi/id/"
    if path.startswith(dmi_prefix):
        field = path[len(dmi_prefix) :]
        if SAFE_DMI_FIELD_PATTERN.match(field):
            return path

    raise SecurityViolationError(f"Read path '{path}' is not in the security allow-list.")
