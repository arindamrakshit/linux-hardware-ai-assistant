"""Unit tests for all hardware output parsers."""

from app.parsers.gpu import parse_lspci_gpus, parse_nvidia_smi
from app.parsers.lscpu import parse_lscpu_json, parse_lscpu_text, parse_proc_cpuinfo
from app.parsers.memory import parse_dmidecode_memory, parse_free_bytes, parse_proc_meminfo
from app.parsers.motherboard import normalize_motherboard_data
from app.parsers.os_info import combine_os_info
from app.parsers.storage import parse_lsblk_json
from tests.conftest import (
    SAMPLE_DMIDECODE_BASEBOARD,
    SAMPLE_DMIDECODE_BIOS,
    SAMPLE_DMIDECODE_MEMORY,
    SAMPLE_DMIDECODE_SYSTEM,
    SAMPLE_FREE_BYTES,
    SAMPLE_LSBLK_JSON,
    SAMPLE_LSCPU_JSON,
    SAMPLE_LSPCI_VMM,
    SAMPLE_NVIDIA_SMI,
    SAMPLE_OS_RELEASE,
    SAMPLE_UNAME,
)


def test_parse_lscpu_json():
    res = parse_lscpu_json(SAMPLE_LSCPU_JSON)
    assert res["model_name"] == "AMD Ryzen 7 7840U w/ Radeon 780M Graphics"
    assert res["physical_cores"] == 8
    assert res["logical_processors"] == 16
    assert res["architecture"] == "x86_64"
    assert res["l3_cache"] == "16 MiB (1 instance)"


def test_parse_lscpu_text_and_proc_cpuinfo():
    text = "Architecture: x86_64\nCPU(s): 4\nCore(s) per socket: 2\nSocket(s): 1\nModel name: Intel Core i5\n"
    res = parse_lscpu_text(text)
    assert res["model_name"] == "Intel Core i5"
    assert res["physical_cores"] == 2
    assert res["logical_processors"] == 4

    cpuinfo = "processor : 0\nmodel name : Test CPU\ncpu MHz : 2400.0\ncore id : 0\n\nprocessor : 1\nmodel name : Test CPU\ncore id : 0\n"
    fb = parse_proc_cpuinfo(cpuinfo)
    assert fb["model_name"] == "Test CPU"
    assert fb["logical_processors"] == 2
    assert fb["physical_cores"] == 1


def test_parse_free_bytes_and_proc_meminfo():
    res = parse_free_bytes(SAMPLE_FREE_BYTES)
    assert res["total_bytes"] == 16777216000
    assert res["total_gb"] == 15.62
    assert res["swap_total_bytes"] == 8589934592

    meminfo = "MemTotal: 16384000 kB\nMemFree: 4096000 kB\nMemAvailable: 8192000 kB\n"
    mi = parse_proc_meminfo(meminfo)
    assert mi["total_bytes"] == 16384000 * 1024
    assert mi["available_bytes"] == 8192000 * 1024


def test_parse_dmidecode_memory_upgradeable():
    res = parse_dmidecode_memory(SAMPLE_DMIDECODE_MEMORY)
    assert res["max_capacity_gb"] == 64.0
    assert res["total_slots"] == 2
    assert res["populated_slots"] == 1
    assert res["empty_slots"] == 1
    assert res["upgrade_possible"] is True
    assert res["slots"][0].memory_type == "DDR5"
    assert res["slots"][0].speed_mts == 5600


def test_parse_dmidecode_memory_soldered():
    soldered = """Handle 0x0010, DMI type 16, 23 bytes
Physical Memory Array
\tMaximum Capacity: 16 GB
\tNumber Of Devices: 1

Handle 0x0011, DMI type 17, 92 bytes
Memory Device
\tSize: 16 GB
\tForm Factor: Row of Chips
\tLocator: Controller0-ChannelA-DIMM0
\tType: LPDDR5
"""
    res = parse_dmidecode_memory(soldered)
    assert res["upgrade_possible"] is False
    assert "soldered" in res["upgrade_assessment"].lower()


def test_parse_lsblk_json():
    res = parse_lsblk_json(SAMPLE_LSBLK_JSON)
    assert res["total_physical_gb"] == 953.87
    disks = [d for d in res["devices"] if d.device_type == "disk"]
    assert len(disks) == 1
    assert disks[0].media_type == "NVMe SSD"
    assert disks[0].model == "Samsung SSD 990 PRO 1TB"


def test_parse_gpu_lspci_and_nvidia_smi():
    gpus = parse_lspci_gpus(SAMPLE_LSPCI_VMM)
    assert len(gpus) == 2
    assert gpus[0].driver == "amdgpu"
    assert gpus[1].is_discrete is True

    nv = parse_nvidia_smi(SAMPLE_NVIDIA_SMI)
    assert len(nv) == 1
    assert nv[0].vram_total_mb == 8188
    assert nv[0].temperature_c == 44.0


def test_parse_motherboard_and_os():
    mobo = normalize_motherboard_data(
        SAMPLE_DMIDECODE_BASEBOARD,
        SAMPLE_DMIDECODE_BIOS,
        SAMPLE_DMIDECODE_SYSTEM,
    )
    assert mobo["manufacturer"] == "LENOVO"
    assert mobo["bios_version"] == "KNCN40WW"

    os_info = combine_os_info(SAMPLE_OS_RELEASE, SAMPLE_UNAME, "3600.5 7200.0")
    assert os_info["distro_pretty_name"] == "Ubuntu 24.04.1 LTS"
    assert os_info["kernel_release"] == "6.8.0-45-generic"
    assert os_info["uptime_seconds"] == 3600.5
