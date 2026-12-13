"""Hardware inspection REST API endpoints."""

from fastapi import APIRouter, Depends, Query, Request

from app.schemas.hardware import (
    CPUInfo,
    GPUInfo,
    MemorySummary,
    MemoryTopology,
    MotherboardInfo,
    OSInfo,
    StorageInfo,
    SystemOverview,
)
from app.services.hardware_service import HardwareService

router = APIRouter(prefix="/api/hardware", tags=["hardware"])


def get_hardware_service(request: Request) -> HardwareService:
    return request.app.state.hardware_service


@router.get("/overview", response_model=SystemOverview)
async def get_overview(
    refresh: bool = Query(default=False),
    service: HardwareService = Depends(get_hardware_service),
) -> SystemOverview:
    """Return full aggregated hardware and OS overview."""
    return await service.get_typed("get_system_overview", force_refresh=refresh)  # type: ignore[return-value]


@router.get("/cpu", response_model=CPUInfo)
async def get_cpu(
    refresh: bool = Query(default=False),
    service: HardwareService = Depends(get_hardware_service),
) -> CPUInfo:
    """Return CPU specifications."""
    return await service.get_typed("get_cpu_info", force_refresh=refresh)  # type: ignore[return-value]


@router.get("/memory", response_model=dict)
async def get_memory(
    refresh: bool = Query(default=False),
    service: HardwareService = Depends(get_hardware_service),
) -> dict:
    """Return both live memory usage summary and physical slot topology."""
    summary: MemorySummary = await service.get_typed("get_memory_summary", force_refresh=refresh)  # type: ignore[assignment]
    topology: MemoryTopology = await service.get_typed("get_memory_topology", force_refresh=refresh)  # type: ignore[assignment]
    return {
        "summary": summary.model_dump(mode="json"),
        "topology": topology.model_dump(mode="json"),
    }


@router.get("/storage", response_model=StorageInfo)
async def get_storage(
    refresh: bool = Query(default=False),
    service: HardwareService = Depends(get_hardware_service),
) -> StorageInfo:
    """Return block storage devices and NVMe/SATA/HDD classification."""
    return await service.get_typed("get_block_devices", force_refresh=refresh)  # type: ignore[return-value]


@router.get("/gpu", response_model=GPUInfo)
async def get_gpu(
    refresh: bool = Query(default=False),
    service: HardwareService = Depends(get_hardware_service),
) -> GPUInfo:
    """Return GPU devices and NVIDIA telemetry when available."""
    return await service.get_typed("get_gpu_info", force_refresh=refresh)  # type: ignore[return-value]


@router.get("/motherboard", response_model=MotherboardInfo)
async def get_motherboard(
    refresh: bool = Query(default=False),
    service: HardwareService = Depends(get_hardware_service),
) -> MotherboardInfo:
    """Return motherboard, system model, and BIOS information."""
    return await service.get_typed("get_motherboard_info", force_refresh=refresh)  # type: ignore[return-value]


@router.get("/os", response_model=OSInfo)
async def get_os(
    refresh: bool = Query(default=False),
    service: HardwareService = Depends(get_hardware_service),
) -> OSInfo:
    """Return Linux distribution, kernel, and uptime information."""
    return await service.get_typed("get_os_info", force_refresh=refresh)  # type: ignore[return-value]
