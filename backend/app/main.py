"""FastAPI application entrypoint and lifespan wiring."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.chat import router as chat_router
from app.api.hardware import router as hardware_router
from app.api.system import router as system_router
from app.core.capabilities import CapabilityDiscoveryService
from app.core.config import Settings, get_settings
from app.orchestrator.assistant import HardwareAssistantOrchestrator
from app.security.executor import SecureCommandExecutor
from app.services.hardware_service import HardwareService
from app.services.llm_service import build_llm_provider
from app.storage.database import DatabaseManager
from app.storage.repository import StorageRepository
from app.tools.hardware_tools import HardwareTools
from app.tools.registry import ToolRegistry


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the FastAPI application."""
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db = DatabaseManager(cfg.database_url)
        await db.init_db()
        repo = StorageRepository(db)

        executor = SecureCommandExecutor(
            default_timeout=cfg.command_timeout_seconds,
            allow_sudo_noninteractive=cfg.allow_sudo_noninteractive,
        )
        cap_service = CapabilityDiscoveryService(cfg, executor)
        hw_tools = HardwareTools(executor)
        registry = ToolRegistry(hw_tools)

        capabilities = await cap_service.discover()
        registry.configure_from_capabilities(capabilities)

        hw_service = HardwareService(registry=registry, repository=repo, settings=cfg)
        llm_provider = build_llm_provider(cfg)
        orchestrator = HardwareAssistantOrchestrator(
            llm=llm_provider,
            registry=registry,
            hardware_service=hw_service,
            repository=repo,
        )

        app.state.settings = cfg
        app.state.db = db
        app.state.repository = repo
        app.state.executor = executor
        app.state.capability_service = cap_service
        app.state.registry = registry
        app.state.hardware_service = hw_service
        app.state.orchestrator = orchestrator

        try:
            yield
        finally:
            await db.close()

    app = FastAPI(
        title=cfg.app_name,
        version="1.0.0",
        description="Secure, grounded Linux hardware Q&A assistant powered by local LLMs.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(system_router)
    app.include_router(hardware_router)
    app.include_router(chat_router)

    return app


app = create_app()
