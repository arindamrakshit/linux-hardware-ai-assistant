"""System capability discovery and health check endpoints."""

from fastapi import APIRouter, Depends, Request

from app.core.capabilities import CapabilityDiscoveryService
from app.core.config import Settings
from app.schemas.system import HealthResponse, SystemCapabilities
from app.tools.registry import ToolRegistry

router = APIRouter(tags=["system"])


def get_capability_service(request: Request) -> CapabilityDiscoveryService:
    return request.app.state.capability_service


def get_registry(request: Request) -> ToolRegistry:
    return request.app.state.registry


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


@router.get("/api/system/capabilities", response_model=SystemCapabilities)
async def get_capabilities(
    cap_service: CapabilityDiscoveryService = Depends(get_capability_service),
    registry: ToolRegistry = Depends(get_registry),
) -> SystemCapabilities:
    """Return live discovered Linux utilities, Ollama status, and registered tools."""
    caps = await cap_service.discover(registered_tools=registry.list_tools())
    return caps


@router.get("/api/health", response_model=HealthResponse)
async def get_health(
    cap_service: CapabilityDiscoveryService = Depends(get_capability_service),
    registry: ToolRegistry = Depends(get_registry),
    settings: Settings = Depends(get_app_settings),
) -> HealthResponse:
    """Return service health and readiness status."""
    caps = await cap_service.discover(registered_tools=registry.list_tools())
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        is_linux=caps.is_linux,
        ollama_available=caps.ollama_available,
        database_ready=True,
        registered_tools_count=len(registry.list_tools()),
    )
