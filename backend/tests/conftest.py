"""Shared pytest fixtures and realistic mocked Linux command outputs."""

import json

from app.security.executor import CommandExecutionResult

SAMPLE_LSCPU_JSON = json.dumps(
    {
        "lscpu": [
            {"field": "Architecture:", "data": "x86_64"},
            {"field": "CPU(s):", "data": "16"},
            {"field": "Thread(s) per core:", "data": "2"},
            {"field": "Core(s) per socket:", "data": "8"},
            {"field": "Socket(s):", "data": "1"},
            {"field": "Vendor ID:", "data": "AuthenticAMD"},
            {"field": "Model name:", "data": "AMD Ryzen 7 7840U w/ Radeon 780M Graphics"},
            {"field": "CPU max MHz:", "data": "5132.0000"},
            {"field": "CPU min MHz:", "data": "400.0000"},
            {"field": "L1d cache:", "data": "256 KiB (8 instances)"},
            {"field": "L1i cache:", "data": "256 KiB (8 instances)"},
            {"field": "L2 cache:", "data": "8 MiB (8 instances)"},
            {"field": "L3 cache:", "data": "16 MiB (1 instance)"},
            {"field": "Virtualization:", "data": "AMD-V"},
            {"field": "Flags:", "data": "fpu vme de pse tsc msr pae mce cx8 apic"},
        ]
    }
)

SAMPLE_FREE_BYTES = """               total        used        free      shared  buff/cache   available
Mem:     16777216000  6442450944  4294967296   536870912  6039797760 10334765056
Swap:     8589934592           0  8589934592
"""

SAMPLE_DMIDECODE_MEMORY = """# dmidecode 3.5
Handle 0x0010, DMI type 16, 23 bytes
Physical Memory Array
\tLocation: System Board Or Motherboard
\tMaximum Capacity: 64 GB
\tNumber Of Devices: 2

Handle 0x0011, DMI type 17, 92 bytes
Memory Device
\tTotal Width: 64 bits
\tSize: 16 GB
\tForm Factor: SODIMM
\tLocator: DIMM 0
\tBank Locator: P0 CHANNEL A
\tType: DDR5
\tSpeed: 5600 MT/s
\tManufacturer: Crucial
\tPart Number: CT16G56C46S5
\tConfigured Memory Speed: 5600 MT/s

Handle 0x0012, DMI type 17, 92 bytes
Memory Device
\tTotal Width: Unknown
\tSize: No Module Installed
\tForm Factor: SODIMM
\tLocator: DIMM 1
\tBank Locator: P0 CHANNEL B
\tType: Unknown
"""

SAMPLE_LSBLK_JSON = json.dumps(
    {
        "blockdevices": [
            {
                "name": "nvme0n1",
                "path": "/dev/nvme0n1",
                "size": 1024209543168,
                "type": "disk",
                "tran": "nvme",
                "rota": False,
                "rm": False,
                "model": "Samsung SSD 990 PRO 1TB",
                "serial": "S6Z2NJ0T123456",
                "mountpoints": [None],
                "fstype": None,
                "children": [
                    {
                        "name": "nvme0n1p1",
                        "path": "/dev/nvme0n1p1",
                        "size": 1073741824,
                        "type": "part",
                        "mountpoints": ["/boot/efi"],
                        "fstype": "vfat",
                    },
                    {
                        "name": "nvme0n1p2",
                        "path": "/dev/nvme0n1p2",
                        "size": 1023134752768,
                        "type": "part",
                        "mountpoints": ["/"],
                        "fstype": "ext4",
                    },
                ],
            }
        ]
    }
)

SAMPLE_LSPCI_VMM = """Slot:\t03:00.0
Class:\tVGA compatible controller [0300]
Vendor:\tAdvanced Micro Devices, Inc. [AMD/ATI] [1002]
Device:\tPhoenix1 [15bf]
Driver:\tamdgpu

Slot:\t01:00.0
Class:\t3D controller [0302]
Vendor:\tNVIDIA Corporation [10de]
Device:\tAD107M [GeForce RTX 4060 Max-Q / Mobile] [28e0]
Driver:\tnvidia
"""

SAMPLE_NVIDIA_SMI = "NVIDIA GeForce RTX 4060 Laptop GPU, 550.90.07, 8188, 512, 44, 5"

SAMPLE_DMIDECODE_BASEBOARD = """Handle 0x0002, DMI type 2, 17 bytes
Base Board Information
\tManufacturer: LENOVO
\tProduct Name: LNVNB161216
\tVersion: SDK0T76461 WIN
"""

SAMPLE_DMIDECODE_BIOS = """Handle 0x0000, DMI type 0, 26 bytes
BIOS Information
\tVendor: LENOVO
\tVersion: KNCN40WW
\tRelease Date: 03/15/2024
"""

SAMPLE_DMIDECODE_SYSTEM = """Handle 0x0001, DMI type 1, 27 bytes
System Information
\tManufacturer: LENOVO
\tProduct Name: 82Y9
"""

SAMPLE_OS_RELEASE = """PRETTY_NAME="Ubuntu 24.04.1 LTS"
NAME="Ubuntu"
VERSION_ID="24.04"
ID=ubuntu
"""

SAMPLE_UNAME = "Linux thinkpad-dev 6.8.0-45-generic #45-Ubuntu SMP PREEMPT_DYNAMIC x86_64"


class FakeExecutor:
    """In-memory fake SecureCommandExecutor for deterministic Linux hardware tests."""

    def __init__(self, overrides: dict[str, CommandExecutionResult] | None = None) -> None:
        self.overrides = overrides or {}
        self.files: dict[str, str] = {
            "/etc/os-release": SAMPLE_OS_RELEASE,
            "/proc/uptime": "12345.67 98765.43",
        }
        self.defaults: dict[str, CommandExecutionResult] = {
            "lscpu_json": CommandExecutionResult(
                command_id="lscpu_json", executable="lscpu", status="success", returncode=0, stdout=SAMPLE_LSCPU_JSON
            ),
            "free_bytes": CommandExecutionResult(
                command_id="free_bytes", executable="free", status="success", returncode=0, stdout=SAMPLE_FREE_BYTES
            ),
            "dmidecode_memory": CommandExecutionResult(
                command_id="dmidecode_memory", executable="dmidecode", status="success", returncode=0, stdout=SAMPLE_DMIDECODE_MEMORY
            ),
            "lsblk_json": CommandExecutionResult(
                command_id="lsblk_json", executable="lsblk", status="success", returncode=0, stdout=SAMPLE_LSBLK_JSON
            ),
            "lspci_verbose": CommandExecutionResult(
                command_id="lspci_verbose", executable="lspci", status="success", returncode=0, stdout=SAMPLE_LSPCI_VMM
            ),
            "nvidia_smi_query": CommandExecutionResult(
                command_id="nvidia_smi_query", executable="nvidia-smi", status="success", returncode=0, stdout=SAMPLE_NVIDIA_SMI
            ),
            "dmidecode_baseboard": CommandExecutionResult(
                command_id="dmidecode_baseboard", executable="dmidecode", status="success", returncode=0, stdout=SAMPLE_DMIDECODE_BASEBOARD
            ),
            "dmidecode_bios": CommandExecutionResult(
                command_id="dmidecode_bios", executable="dmidecode", status="success", returncode=0, stdout=SAMPLE_DMIDECODE_BIOS
            ),
            "dmidecode_system": CommandExecutionResult(
                command_id="dmidecode_system", executable="dmidecode", status="success", returncode=0, stdout=SAMPLE_DMIDECODE_SYSTEM
            ),
            "uname_all": CommandExecutionResult(
                command_id="uname_all", executable="uname", status="success", returncode=0, stdout=SAMPLE_UNAME
            ),
        }

    def resolve_executable(self, executable: str) -> str | None:
        return f"/usr/bin/{executable}"

    @staticmethod
    def _is_root() -> bool:
        return False

    async def execute(self, command_id: str, extra_args: tuple[str, ...] = ()) -> CommandExecutionResult:
        if command_id in self.overrides:
            return self.overrides[command_id]
        return self.defaults.get(
            command_id,
            CommandExecutionResult(
                command_id=command_id,
                executable=command_id,
                status="missing_utility",
                error=f"Utility '{command_id}' not available.",
            ),
        )

    async def read_system_file(self, path: str, max_bytes: int = 262_144) -> str | None:
        return self.files.get(path)
