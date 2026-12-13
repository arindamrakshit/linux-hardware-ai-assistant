"""Normalized Pydantic schemas for Linux hardware inspection."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class AvailabilityStatus(StrEnum):
    """Availability state of a hardware inspection tool result."""

    AVAILABLE = "available"
    PARTIAL = "partial"
    UNAVAILABLE = "unavailable"
    PERMISSION_DENIED = "permission_denied"
    ERROR = "error"


class ToolResultMetadata(BaseModel):
    """Provenance and reliability metadata attached to every hardware result."""

    tool_name: str
    sources: list[str] = Field(default_factory=list)
    status: AvailabilityStatus = AvailabilityStatus.UNAVAILABLE
    verified: bool = False
    cached: bool = False
    collected_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    errors: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class CPUInfo(BaseModel):
    """Normalized CPU specification from lscpu and /proc/cpuinfo."""

    model_name: str | None = None
    vendor_id: str | None = None
    architecture: str | None = None
    physical_cores: int | None = None
    logical_processors: int | None = None
    sockets: int | None = None
    threads_per_core: int | None = None
    base_mhz: float | None = None
    max_mhz: float | None = None
    min_mhz: float | None = None
    l1d_cache: str | None = None
    l1i_cache: str | None = None
    l2_cache: str | None = None
    l3_cache: str | None = None
    virtualization: str | None = None
    flags_sample: list[str] = Field(default_factory=list)
    metadata: ToolResultMetadata


class MemorySummary(BaseModel):
    """Normalized volatile memory usage from free and /proc/meminfo."""

    total_bytes: int | None = None
    available_bytes: int | None = None
    used_bytes: int | None = None
    free_bytes: int | None = None
    buffers_cache_bytes: int | None = None
    swap_total_bytes: int | None = None
    swap_used_bytes: int | None = None
    swap_free_bytes: int | None = None
    total_gb: float | None = None
    available_gb: float | None = None
    used_gb: float | None = None
    metadata: ToolResultMetadata


class MemorySlotInfo(BaseModel):
    """Physical DIMM/SO-DIMM slot details from dmidecode."""

    locator: str | None = None
    bank_locator: str | None = None
    populated: bool = False
    size_bytes: int | None = None
    size_gb: float | None = None
    memory_type: str | None = None
    form_factor: str | None = None
    speed_mts: int | None = None
    configured_speed_mts: int | None = None
    manufacturer: str | None = None
    part_number: str | None = None


class MemoryTopology(BaseModel):
    """Physical RAM slot layout and upgradeability data from dmidecode."""

    max_capacity_bytes: int | None = None
    max_capacity_gb: float | None = None
    total_slots: int | None = None
    populated_slots: int | None = None
    empty_slots: int | None = None
    slots: list[MemorySlotInfo] = Field(default_factory=list)
    upgrade_possible: bool | None = None
    upgrade_assessment: str = "Unable to verify memory upgradeability."
    metadata: ToolResultMetadata


class BlockDeviceInfo(BaseModel):
    """Storage device details from lsblk and /sys/block."""

    name: str
    path: str | None = None
    model: str | None = None
    serial: str | None = None
    size_bytes: int | None = None
    size_gb: float | None = None
    device_type: str | None = None
    transport: str | None = None
    media_type: str | None = None  # NVMe, SATA SSD, HDD, Unknown
    rotational: bool | None = None
    removable: bool | None = None
    mountpoints: list[str] = Field(default_factory=list)
    filesystem: str | None = None


class StorageInfo(BaseModel):
    """Normalized block storage summary."""

    devices: list[BlockDeviceInfo] = Field(default_factory=list)
    total_physical_bytes: int | None = None
    total_physical_gb: float | None = None
    metadata: ToolResultMetadata


class GPUDeviceInfo(BaseModel):
    """Normalized GPU information from lspci and nvidia-smi."""

    vendor: str | None = None
    name: str | None = None
    pci_slot: str | None = None
    driver: str | None = None
    vram_total_mb: int | None = None
    vram_used_mb: int | None = None
    temperature_c: float | None = None
    utilization_percent: float | None = None
    is_discrete: bool | None = None


class GPUInfo(BaseModel):
    """Normalized GPU collection."""

    gpus: list[GPUDeviceInfo] = Field(default_factory=list)
    nvidia_smi_available: bool = False
    metadata: ToolResultMetadata


class MotherboardInfo(BaseModel):
    """Normalized motherboard, system, and BIOS information."""

    manufacturer: str | None = None
    product_name: str | None = None
    version: str | None = None
    system_vendor: str | None = None
    system_product: str | None = None
    bios_vendor: str | None = None
    bios_version: str | None = None
    bios_release_date: str | None = None
    metadata: ToolResultMetadata


class OSInfo(BaseModel):
    """Normalized Linux distribution and kernel information."""

    distro_name: str | None = None
    distro_pretty_name: str | None = None
    distro_version: str | None = None
    distro_id: str | None = None
    kernel_release: str | None = None
    kernel_version: str | None = None
    architecture: str | None = None
    hostname: str | None = None
    uptime_seconds: float | None = None
    metadata: ToolResultMetadata


class SystemOverview(BaseModel):
    """Aggregated hardware overview combining all inspection domains."""

    cpu: CPUInfo
    memory_summary: MemorySummary
    memory_topology: MemoryTopology
    storage: StorageInfo
    gpu: GPUInfo
    motherboard: MotherboardInfo
    os: OSInfo
    collected_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    summary_notes: list[str] = Field(default_factory=list)

    def to_compact_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary for LLM tool responses."""
        return self.model_dump(mode="json")
