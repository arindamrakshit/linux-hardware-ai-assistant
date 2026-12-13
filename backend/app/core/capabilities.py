"""Startup system capability discovery service."""

import platform
import shutil
from pathlib import Path

import httpx

from app.core.config import Settings
from app.parsers.os_info import parse_os_release
from app.schemas.system import SystemCapabilities, UtilityStatus
from app.security.executor import SecureCommandExecutor

INSPECTION_UTILITIES: list[tuple[str, bool, str]] = [
    ("lscpu", False, "CPU topology and architecture"),
    ("free", False, "RAM and swap usage summary"),
    ("lsblk", False, "Block devices, NVMe/SATA SSD/HDD detection"),
    ("lspci", False, "PCI devices including integrated and discrete GPUs"),
    ("dmidecode", True, "Physical RAM slots, max capacity, motherboard & BIOS"),
    ("nvidia-smi", False, "NVIDIA GPU telemetry and VRAM metrics"),
    ("uname", False, "Kernel release and architecture"),
]


class CapabilityDiscoveryService:
    """Discovers available OS utilities, permissions, and local Ollama models."""

    def __init__(self, settings: Settings, executor: SecureCommandExecutor) -> None:
        self.settings = settings
        self.executor = executor

    async def discover(self, registered_tools: list[str] | None = None) -> SystemCapabilities:
        """Inspect host environment safely without crashing on missing tools."""
        sys_platform = platform.system()
        is_linux = sys_platform.lower() == "linux"
        distro_name = self._detect_distro() if is_linux else None

        utilities: list[UtilityStatus] = []
        for name, req_priv, note in INSPECTION_UTILITIES:
            path = self.executor.resolve_executable(name) if is_linux else shutil.which(name)
            utilities.append(
                UtilityStatus(
                    name=name,
                    available=path is not None,
                    path=path,
                    requires_privilege=req_priv,
                    note=note,
                )
            )

        sudo_path = (
            self.executor.resolve_executable("sudo") if is_linux else shutil.which("sudo")
        )
        ollama_ok, ollama_models = await self._probe_ollama()

        return SystemCapabilities(
            platform=sys_platform,
            is_linux=is_linux,
            distro_name=distro_name,
            running_as_root=self.executor._is_root(),
            sudo_available=sudo_path is not None,
            ollama_available=ollama_ok,
            ollama_base_url=self.settings.ollama_base_url,
            ollama_models=ollama_models,
            configured_model=self.settings.ollama_model,
            cloud_llm_enabled=self.settings.cloud_llm_enabled,
            utilities=utilities,
            registered_tools=registered_tools or [],
        )

    @staticmethod
    def _detect_distro() -> str | None:
        for candidate in ("/etc/os-release", "/usr/lib/os-release"):
            path = Path(candidate)
            if path.is_file():
                try:
                    parsed = parse_os_release(path.read_text(encoding="utf-8", errors="replace"))
                    return parsed.get("distro_pretty_name") or parsed.get("distro_name")
                except OSError:
                    continue
        return None

    async def _probe_ollama(self) -> tuple[bool, list[str]]:
        url = f"{self.settings.ollama_base_url.rstrip('/')}/api/tags"
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                resp = await client.get(url)
                if resp.status_code != 200:
                    return False, []
                payload = resp.json()
                models = [
                    str(m.get("name"))
                    for m in payload.get("models", [])
                    if m.get("name")
                ]
                return True, models
        except (httpx.HTTPError, ValueError):
            return False, []
