"""Hardware service providing cached and fresh tool execution."""

import time
from typing import Any

from pydantic import BaseModel

from app.core.config import Settings
from app.schemas.chat import ToolCallRecord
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
from app.storage.repository import StorageRepository
from app.tools.registry import ToolRegistry

TOOL_SCHEMA_MAP: dict[str, type[BaseModel]] = {
    "get_cpu_info": CPUInfo,
    "get_memory_summary": MemorySummary,
    "get_memory_topology": MemoryTopology,
    "get_block_devices": StorageInfo,
    "get_gpu_info": GPUInfo,
    "get_motherboard_info": MotherboardInfo,
    "get_os_info": OSInfo,
    "get_system_overview": SystemOverview,
}


class HardwareService:
    """Coordinates tool execution with SQLite TTL caching."""

    def __init__(
        self,
        registry: ToolRegistry,
        repository: StorageRepository,
        settings: Settings,
    ) -> None:
        self.registry = registry
        self.repository = repository
        self.settings = settings

    async def run_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        force_refresh: bool = False,
    ) -> tuple[dict[str, Any], ToolCallRecord]:
        """Execute or return cached output for an allow-listed hardware tool."""
        started = time.perf_counter()

        if not force_refresh:
            cached_payload = await self.repository.get_cached_hardware(
                tool_name, self.settings.hardware_cache_ttl_seconds
            )
            if cached_payload is not None:
                if "metadata" in cached_payload and isinstance(cached_payload["metadata"], dict):
                    cached_payload["metadata"]["cached"] = True
                meta = cached_payload.get("metadata", {})
                elapsed = round((time.perf_counter() - started) * 1000, 2)
                record = ToolCallRecord(
                    tool_name=tool_name,
                    arguments=arguments or {},
                    status=str(meta.get("status", "available")),
                    sources=list(meta.get("sources", [])),
                    verified=bool(meta.get("verified", False)),
                    cached=True,
                    duration_ms=elapsed,
                )
                return cached_payload, record

        model_result = await self.registry.execute_tool(tool_name, arguments=arguments)
        payload = model_result.model_dump(mode="json")
        await self.repository.set_cached_hardware(tool_name, payload)

        meta = payload.get("metadata", {})
        status = str(meta.get("status", "available"))
        sources = list(meta.get("sources", []))
        verified = bool(meta.get("verified", False))
        errors = list(meta.get("errors", []))
        if tool_name == "get_system_overview":
            status = "available"
            verified = True
            sources = ["aggregated"]

        elapsed = round((time.perf_counter() - started) * 1000, 2)
        record = ToolCallRecord(
            tool_name=tool_name,
            arguments=arguments or {},
            status=status,
            sources=sources,
            verified=verified,
            cached=False,
            duration_ms=elapsed,
            error="; ".join(errors) if errors else None,
        )
        return payload, record

    async def get_typed(self, tool_name: str, force_refresh: bool = False) -> BaseModel:
        """Execute tool and return validated Pydantic model."""
        payload, _ = await self.run_tool(tool_name, force_refresh=force_refresh)
        schema_cls = TOOL_SCHEMA_MAP[tool_name]
        return schema_cls.model_validate(payload)
