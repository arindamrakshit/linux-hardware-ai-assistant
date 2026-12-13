"""Pydantic schemas for system capability discovery and health checks."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class UtilityStatus(BaseModel):
    """Availability status of a Linux system inspection utility."""

    name: str
    available: bool
    path: str | None = None
    requires_privilege: bool = False
    note: str | None = None


class SystemCapabilities(BaseModel):
    """Startup-discovered host capabilities and registered tools."""

    platform: str
    is_linux: bool
    distro_name: str | None = None
    running_as_root: bool = False
    sudo_available: bool = False
    ollama_available: bool = False
    ollama_base_url: str
    ollama_models: list[str] = Field(default_factory=list)
    configured_model: str
    cloud_llm_enabled: bool = False
    utilities: list[UtilityStatus] = Field(default_factory=list)
    registered_tools: list[str] = Field(default_factory=list)
    discovered_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class HealthResponse(BaseModel):
    """Service health status."""

    status: str
    app_name: str
    is_linux: bool
    ollama_available: bool
    database_ready: bool
    registered_tools_count: int
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
