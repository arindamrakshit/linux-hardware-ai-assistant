"""Tests for all 8 hardware inspection tools and error/permission handling."""

from app.schemas.hardware import AvailabilityStatus
from app.security.executor import CommandExecutionResult
from app.tools.hardware_tools import HardwareTools
from tests.conftest import FakeExecutor


async def test_all_eight_tools_succeed_with_mocked_outputs():
    tools = HardwareTools(FakeExecutor())  # type: ignore[arg-type]

    cpu = await tools.get_cpu_info()
    assert cpu.metadata.status == AvailabilityStatus.AVAILABLE
    assert cpu.physical_cores == 8

    mem_sum = await tools.get_memory_summary()
    assert mem_sum.metadata.status == AvailabilityStatus.AVAILABLE
    assert mem_sum.total_gb == 15.62

    mem_topo = await tools.get_memory_topology()
    assert mem_topo.metadata.status == AvailabilityStatus.AVAILABLE
    assert mem_topo.empty_slots == 1

    storage = await tools.get_block_devices()
    assert storage.metadata.status == AvailabilityStatus.AVAILABLE
    assert storage.devices[0].media_type == "NVMe SSD"

    gpu = await tools.get_gpu_info()
    assert gpu.metadata.status == AvailabilityStatus.AVAILABLE
    assert gpu.nvidia_smi_available is True
    assert any(g.vram_total_mb == 8188 for g in gpu.gpus)

    mobo = await tools.get_motherboard_info()
    assert mobo.metadata.status == AvailabilityStatus.AVAILABLE
    assert mobo.manufacturer == "LENOVO"

    os_info = await tools.get_os_info()
    assert os_info.metadata.status == AvailabilityStatus.AVAILABLE
    assert os_info.distro_id == "ubuntu"

    overview = await tools.get_system_overview()
    assert overview.cpu.metadata.verified is True
    assert overview.storage.metadata.verified is True


async def test_permission_denied_on_dmidecode_reports_unverified():
    executor = FakeExecutor(
        overrides={
            "dmidecode_memory": CommandExecutionResult(
                command_id="dmidecode_memory",
                executable="dmidecode",
                status="permission_denied",
                returncode=1,
                error="Insufficient permissions to run 'dmidecode'.",
            )
        }
    )
    tools = HardwareTools(executor)  # type: ignore[arg-type]
    topo = await tools.get_memory_topology()

    assert topo.metadata.status == AvailabilityStatus.PERMISSION_DENIED
    assert topo.metadata.verified is False
    assert topo.max_capacity_gb is None
    assert topo.upgrade_possible is None


async def test_missing_utilities_do_not_crash():
    executor = FakeExecutor(
        overrides={
            "lscpu_json": CommandExecutionResult(
                command_id="lscpu_json", executable="lscpu", status="missing_utility", error="missing"
            ),
            "lscpu_text": CommandExecutionResult(
                command_id="lscpu_text", executable="lscpu", status="missing_utility", error="missing"
            ),
            "lsblk_json": CommandExecutionResult(
                command_id="lsblk_json", executable="lsblk", status="missing_utility", error="missing"
            ),
        }
    )
    tools = HardwareTools(executor)  # type: ignore[arg-type]

    cpu = await tools.get_cpu_info()
    assert cpu.metadata.status == AvailabilityStatus.UNAVAILABLE
    assert cpu.metadata.verified is False

    storage = await tools.get_block_devices()
    assert storage.metadata.status == AvailabilityStatus.UNAVAILABLE
    assert storage.devices == []
