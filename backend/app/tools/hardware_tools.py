"""Independent, read-only Linux hardware inspection tools.

Each tool delegates command/file access strictly through SecureCommandExecutor,
parses output into normalized Pydantic schemas, and attaches provenance metadata.
Never fabricates or simulates hardware specifications.
"""

import asyncio
import json

from app.parsers.gpu import parse_lspci_gpus, parse_nvidia_smi
from app.parsers.lscpu import parse_lscpu_json, parse_lscpu_text, parse_proc_cpuinfo
from app.parsers.memory import (
    parse_dmidecode_memory,
    parse_free_bytes,
    parse_proc_meminfo,
)
from app.parsers.motherboard import normalize_motherboard_data
from app.parsers.os_info import combine_os_info
from app.parsers.storage import parse_lsblk_json
from app.schemas.hardware import (
    AvailabilityStatus,
    CPUInfo,
    GPUDeviceInfo,
    GPUInfo,
    MemorySummary,
    MemoryTopology,
    MotherboardInfo,
    OSInfo,
    StorageInfo,
    SystemOverview,
    ToolResultMetadata,
)
from app.security.executor import SecureCommandExecutor


class HardwareTools:
    """Collection of the 8 predefined hardware inspection tools."""

    def __init__(self, executor: SecureCommandExecutor) -> None:
        self.executor = executor

    async def get_cpu_info(self) -> CPUInfo:
        """Inspect CPU model, cores, threads, frequencies, and caches."""
        sources: list[str] = []
        errors: list[str] = []
        parsed: dict = {}

        res_json = await self.executor.execute("lscpu_json")
        if res_json.status == "success" and res_json.stdout.strip():
            try:
                parsed = parse_lscpu_json(res_json.stdout)
                sources.append("lscpu -J")
            except (json.JSONDecodeError, ValueError) as exc:
                errors.append(f"lscpu JSON parse error: {exc}")
        elif res_json.error:
            errors.append(res_json.error)

        if not parsed:
            res_text = await self.executor.execute("lscpu_text")
            if res_text.status == "success" and res_text.stdout.strip():
                parsed = parse_lscpu_text(res_text.stdout)
                sources.append("lscpu")
            elif res_text.error and res_text.error not in errors:
                errors.append(res_text.error)

        if not parsed:
            cpuinfo_raw = await self.executor.read_system_file("/proc/cpuinfo")
            if cpuinfo_raw:
                parsed = parse_proc_cpuinfo(cpuinfo_raw)
                sources.append("/proc/cpuinfo")

        status = AvailabilityStatus.AVAILABLE if parsed else AvailabilityStatus.UNAVAILABLE
        return CPUInfo(
            **parsed,
            metadata=ToolResultMetadata(
                tool_name="get_cpu_info",
                sources=sources,
                status=status,
                verified=bool(parsed),
                errors=errors,
            ),
        )

    async def get_memory_summary(self) -> MemorySummary:
        """Inspect installed, available, used, and swap memory."""
        sources: list[str] = []
        errors: list[str] = []
        parsed: dict = {}

        res = await self.executor.execute("free_bytes")
        if res.status == "success" and res.stdout.strip():
            parsed = parse_free_bytes(res.stdout)
            if parsed:
                sources.append("free -b")
        elif res.error:
            errors.append(res.error)

        if not parsed:
            meminfo = await self.executor.read_system_file("/proc/meminfo")
            if meminfo:
                parsed = parse_proc_meminfo(meminfo)
                if parsed:
                    sources.append("/proc/meminfo")

        status = AvailabilityStatus.AVAILABLE if parsed else AvailabilityStatus.UNAVAILABLE
        return MemorySummary(
            **parsed,
            metadata=ToolResultMetadata(
                tool_name="get_memory_summary",
                sources=sources,
                status=status,
                verified=bool(parsed),
                errors=errors,
            ),
        )

    async def get_memory_topology(self) -> MemoryTopology:
        """Inspect physical RAM slots, speeds, and maximum supported capacity."""
        res = await self.executor.execute("dmidecode_memory")
        if res.status == "success" and res.stdout.strip():
            parsed = parse_dmidecode_memory(res.stdout)
            has_data = bool(parsed.get("slots") or parsed.get("max_capacity_bytes"))
            status = AvailabilityStatus.AVAILABLE if has_data else AvailabilityStatus.PARTIAL
            notes = []
            if res.used_privilege_escalation:
                notes.append("Collected via non-interactive scoped sudo.")
            return MemoryTopology(
                **parsed,
                metadata=ToolResultMetadata(
                    tool_name="get_memory_topology",
                    sources=["dmidecode -t memory"],
                    status=status,
                    verified=has_data,
                    notes=notes,
                ),
            )

        status = (
            AvailabilityStatus.PERMISSION_DENIED
            if res.status == "permission_denied"
            else AvailabilityStatus.UNAVAILABLE
        )
        return MemoryTopology(
            upgrade_possible=None,
            upgrade_assessment=(
                "Cannot verify RAM slots or maximum supported capacity because "
                f"dmidecode returned '{res.status}'."
            ),
            metadata=ToolResultMetadata(
                tool_name="get_memory_topology",
                sources=[],
                status=status,
                verified=False,
                errors=[res.error] if res.error else [],
            ),
        )

    async def get_block_devices(self) -> StorageInfo:
        """Inspect disks, partitions, NVMe/SATA/HDD media types, and capacities."""
        res = await self.executor.execute("lsblk_json")
        if res.status == "success" and res.stdout.strip():
            try:
                parsed = parse_lsblk_json(res.stdout)
                return StorageInfo(
                    **parsed,
                    metadata=ToolResultMetadata(
                        tool_name="get_block_devices",
                        sources=["lsblk -J -b"],
                        status=AvailabilityStatus.AVAILABLE,
                        verified=True,
                    ),
                )
            except (json.JSONDecodeError, ValueError) as exc:
                return StorageInfo(
                    metadata=ToolResultMetadata(
                        tool_name="get_block_devices",
                        sources=["lsblk -J -b"],
                        status=AvailabilityStatus.ERROR,
                        verified=False,
                        errors=[f"Failed to parse lsblk JSON: {exc}"],
                    )
                )

        return StorageInfo(
            metadata=ToolResultMetadata(
                tool_name="get_block_devices",
                sources=[],
                status=AvailabilityStatus.UNAVAILABLE,
                verified=False,
                errors=[res.error] if res.error else [],
            )
        )

    async def get_gpu_info(self) -> GPUInfo:
        """Inspect integrated and discrete GPUs via lspci and nvidia-smi."""
        sources: list[str] = []
        errors: list[str] = []
        gpus: list[GPUDeviceInfo] = []
        nvidia_available = False

        lspci_res, nv_res = await asyncio.gather(
            self.executor.execute("lspci_verbose"),
            self.executor.execute("nvidia_smi_query"),
        )

        if lspci_res.status == "success" and lspci_res.stdout.strip():
            gpus.extend(parse_lspci_gpus(lspci_res.stdout))
            sources.append("lspci -vmm -nn")
        elif lspci_res.error:
            errors.append(lspci_res.error)

        if nv_res.status == "success" and nv_res.stdout.strip():
            nvidia_available = True
            nv_gpus = parse_nvidia_smi(nv_res.stdout)
            sources.append("nvidia-smi")
            # Enrich matching NVIDIA PCI entries or append if lspci was unavailable
            for nv in nv_gpus:
                matched = next(
                    (g for g in gpus if g.vendor and "nvidia" in g.vendor.lower()),
                    None,
                )
                if matched:
                    matched.vram_total_mb = nv.vram_total_mb
                    matched.vram_used_mb = nv.vram_used_mb
                    matched.temperature_c = nv.temperature_c
                    matched.utilization_percent = nv.utilization_percent
                    matched.driver = matched.driver or nv.driver
                else:
                    gpus.append(nv)

        status = AvailabilityStatus.AVAILABLE if sources else AvailabilityStatus.UNAVAILABLE
        return GPUInfo(
            gpus=gpus,
            nvidia_smi_available=nvidia_available,
            metadata=ToolResultMetadata(
                tool_name="get_gpu_info",
                sources=sources,
                status=status,
                verified=bool(sources),
                errors=errors,
            ),
        )

    async def get_motherboard_info(self) -> MotherboardInfo:
        """Inspect motherboard, system model, and BIOS via dmidecode or /sys DMI."""
        sources: list[str] = []
        errors: list[str] = []

        bb_res, bios_res, sys_res = await asyncio.gather(
            self.executor.execute("dmidecode_baseboard"),
            self.executor.execute("dmidecode_bios"),
            self.executor.execute("dmidecode_system"),
        )

        bb_raw = bb_res.stdout if bb_res.status == "success" else None
        bios_raw = bios_res.stdout if bios_res.status == "success" else None
        sys_raw = sys_res.stdout if sys_res.status == "success" else None

        if bb_raw or bios_raw or sys_raw:
            sources.append("dmidecode")
        else:
            for r in (bb_res, bios_res, sys_res):
                if r.error and r.error not in errors:
                    errors.append(r.error)

        # Read-only /sys/class/dmi/id fallback (often readable without root)
        dmi_fields = [
            "board_vendor",
            "board_name",
            "board_version",
            "sys_vendor",
            "product_name",
            "bios_vendor",
            "bios_version",
            "bios_date",
        ]
        dmi_values = await asyncio.gather(
            *(self.executor.read_system_file(f"/sys/class/dmi/id/{f}") for f in dmi_fields)
        )
        sysfs_dmi = {
            f: val.strip() if val else None
            for f, val in zip(dmi_fields, dmi_values, strict=True)
        }
        if any(sysfs_dmi.values()):
            sources.append("/sys/class/dmi/id")

        normalized = normalize_motherboard_data(bb_raw, bios_raw, sys_raw, sysfs_dmi)
        has_any = any(v is not None for v in normalized.values())

        if has_any:
            status = AvailabilityStatus.AVAILABLE
        elif bb_res.status == "permission_denied":
            status = AvailabilityStatus.PERMISSION_DENIED
        else:
            status = AvailabilityStatus.UNAVAILABLE

        return MotherboardInfo(
            **normalized,
            metadata=ToolResultMetadata(
                tool_name="get_motherboard_info",
                sources=sources,
                status=status,
                verified=has_any,
                errors=errors,
            ),
        )

    async def get_os_info(self) -> OSInfo:
        """Inspect Linux distribution, kernel release, architecture, and uptime."""
        sources: list[str] = []
        errors: list[str] = []

        os_rel = await self.executor.read_system_file("/etc/os-release")
        if os_rel is None:
            os_rel = await self.executor.read_system_file("/usr/lib/os-release")
        if os_rel:
            sources.append("/etc/os-release")

        uname_res = await self.executor.execute("uname_all")
        uname_raw = None
        if uname_res.status == "success" and uname_res.stdout.strip():
            uname_raw = uname_res.stdout
            sources.append("uname")
        elif uname_res.error:
            errors.append(uname_res.error)

        uptime_raw = await self.executor.read_system_file("/proc/uptime")
        if uptime_raw:
            sources.append("/proc/uptime")

        combined = combine_os_info(os_rel, uname_raw, uptime_raw)
        has_any = any(v is not None for v in combined.values())
        status = AvailabilityStatus.AVAILABLE if has_any else AvailabilityStatus.UNAVAILABLE

        return OSInfo(
            **combined,
            metadata=ToolResultMetadata(
                tool_name="get_os_info",
                sources=sources,
                status=status,
                verified=has_any,
                errors=errors,
            ),
        )

    async def get_system_overview(self) -> SystemOverview:
        """Collect an aggregated snapshot across all hardware domains."""
        cpu, mem_sum, mem_topo, storage, gpu, mobo, os_info = await asyncio.gather(
            self.get_cpu_info(),
            self.get_memory_summary(),
            self.get_memory_topology(),
            self.get_block_devices(),
            self.get_gpu_info(),
            self.get_motherboard_info(),
            self.get_os_info(),
        )
        notes: list[str] = []
        if not mem_topo.metadata.verified:
            notes.append(
                "Memory slot topology requires elevated read access (dmidecode); "
                "slot count and max supported RAM could not be verified."
            )
        return SystemOverview(
            cpu=cpu,
            memory_summary=mem_sum,
            memory_topology=mem_topo,
            storage=storage,
            gpu=gpu,
            motherboard=mobo,
            os=os_info,
            summary_notes=notes,
        )
