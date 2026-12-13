"""Tool registry mapping allow-listed tool names to Ollama/OpenAI JSON schemas."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.core.exceptions import UnauthorizedToolError
from app.schemas.system import SystemCapabilities
from app.tools.hardware_tools import HardwareTools


@dataclass(frozen=True)
class RegisteredTool:
    """Descriptor for an allow-listed hardware inspection tool."""

    name: str
    description: str
    handler: Callable[[], Awaitable[BaseModel]]
    required_utilities: tuple[str, ...] = ()

    def to_ollama_schema(self) -> dict[str, Any]:
        """Return OpenAI/Ollama-compatible function-calling tool schema."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
            },
        }


class ToolRegistry:
    """Strict allow-list registry of hardware inspection tools."""

    def __init__(self, hardware_tools: HardwareTools) -> None:
        self._all_tools: dict[str, RegisteredTool] = {
            "get_cpu_info": RegisteredTool(
                name="get_cpu_info",
                description=(
                    "Inspect CPU model, vendor, architecture, physical cores, "
                    "logical threads, clock speeds, and caches."
                ),
                handler=hardware_tools.get_cpu_info,
                required_utilities=("lscpu",),
            ),
            "get_memory_summary": RegisteredTool(
                name="get_memory_summary",
                description=(
                    "Inspect total installed RAM, available RAM, used RAM, and swap memory."
                ),
                handler=hardware_tools.get_memory_summary,
                required_utilities=("free",),
            ),
            "get_memory_topology": RegisteredTool(
                name="get_memory_topology",
                description=(
                    "Inspect physical RAM slots (populated vs empty), DIMM speeds, "
                    "maximum supported RAM capacity, and RAM upgradeability."
                ),
                handler=hardware_tools.get_memory_topology,
                required_utilities=("dmidecode",),
            ),
            "get_block_devices": RegisteredTool(
                name="get_block_devices",
                description=(
                    "Inspect storage drives, partitions, capacities, and whether drives "
                    "are NVMe SSD, SATA SSD, or HDD."
                ),
                handler=hardware_tools.get_block_devices,
                required_utilities=("lsblk",),
            ),
            "get_gpu_info": RegisteredTool(
                name="get_gpu_info",
                description=(
                    "Inspect integrated and discrete GPUs, PCI drivers, and NVIDIA VRAM/metrics."
                ),
                handler=hardware_tools.get_gpu_info,
                required_utilities=("lspci",),
            ),
            "get_motherboard_info": RegisteredTool(
                name="get_motherboard_info",
                description=(
                    "Inspect motherboard manufacturer, model, system product name, and BIOS version."
                ),
                handler=hardware_tools.get_motherboard_info,
                required_utilities=(),
            ),
            "get_os_info": RegisteredTool(
                name="get_os_info",
                description=(
                    "Inspect Linux distribution name, version, kernel release, architecture, and uptime."
                ),
                handler=hardware_tools.get_os_info,
                required_utilities=(),
            ),
            "get_system_overview": RegisteredTool(
                name="get_system_overview",
                description=(
                    "Collect a complete hardware and OS overview across CPU, RAM, storage, "
                    "GPU, motherboard, and Linux distribution."
                ),
                handler=hardware_tools.get_system_overview,
                required_utilities=(),
            ),
        }
        self._active_tools: dict[str, RegisteredTool] = dict(self._all_tools)

    def configure_from_capabilities(self, capabilities: SystemCapabilities) -> list[str]:
        """Register only tools whose required utilities (or /proc fallbacks) are available."""
        available_utils = {u.name for u in capabilities.utilities if u.available}
        active: dict[str, RegisteredTool] = {}

        for name, tool in self._all_tools.items():
            # Tools with /proc or /sys fallbacks remain active on Linux even if a CLI is missing
            has_proc_fallback = name in (
                "get_cpu_info",
                "get_memory_summary",
                "get_motherboard_info",
                "get_os_info",
                "get_system_overview",
            )
            if not tool.required_utilities:
                active[name] = tool
            elif any(req in available_utils for req in tool.required_utilities):
                active[name] = tool
            elif capabilities.is_linux and has_proc_fallback:
                active[name] = tool

        self._active_tools = active
        return list(self._active_tools.keys())

    def list_tools(self) -> list[str]:
        """Return names of currently registered tools."""
        return list(self._active_tools.keys())

    def get_llm_tool_schemas(self) -> list[dict[str, Any]]:
        """Return tool schemas formatted for Ollama / OpenAI tool calling."""
        return [tool.to_ollama_schema() for tool in self._active_tools.values()]

    async def execute_tool(self, tool_name: str, arguments: dict[str, Any] | None = None) -> BaseModel:
        """Execute a registered tool after strict allow-list and parameter validation."""
        if arguments:
            # None of our read-only hardware tools accept arbitrary parameters.
            unknown_keys = [k for k in arguments if k is not None]
            if unknown_keys:
                raise UnauthorizedToolError(
                    f"Tool '{tool_name}' does not accept parameters: {unknown_keys}"
                )

        tool = self._active_tools.get(tool_name)
        if tool is None:
            if tool_name in self._all_tools:
                raise UnauthorizedToolError(
                    f"Tool '{tool_name}' is unavailable on this system (missing required utilities)."
                )
            raise UnauthorizedToolError(f"Unknown or unauthorized tool: '{tool_name}'.")

        return await tool.handler()
