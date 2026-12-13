"""Integration tests for FastAPI backend endpoints using httpx AsyncClient."""

import httpx
import pytest

from app.core.config import Settings
from app.main import create_app
from app.orchestrator.assistant import HardwareAssistantOrchestrator
from app.services.hardware_service import HardwareService
from app.services.llm_service import LLMResponse, LLMToolCall
from app.storage.database import DatabaseManager
from app.storage.repository import StorageRepository
from app.tools.hardware_tools import HardwareTools
from app.tools.registry import ToolRegistry
from tests.conftest import FakeExecutor
from tests.test_orchestrator import ScriptedLLMProvider


@pytest.fixture
async def api_client(tmp_path):
    settings = Settings(database_url=f"sqlite+aiosqlite:///{tmp_path}/api_test.db")
    app = create_app(settings)

    db = DatabaseManager(settings.database_url)
    await db.init_db()
    repo = StorageRepository(db)
    executor = FakeExecutor()
    hw_tools = HardwareTools(executor)  # type: ignore[arg-type]
    registry = ToolRegistry(hw_tools)
    hw_service = HardwareService(registry=registry, repository=repo, settings=settings)
    llm = ScriptedLLMProvider(
        [
            LLMResponse(
                content="",
                tool_calls=[LLMToolCall(id="c1", name="get_cpu_info")],
                model="qwen2.5:7b-instruct",
                provider="ollama",
            ),
            LLMResponse(
                content="You have an AMD Ryzen 7 7840U with 8 cores and 16 threads.",
                model="qwen2.5:7b-instruct",
                provider="ollama",
            ),
        ]
    )
    orchestrator = HardwareAssistantOrchestrator(
        llm=llm, registry=registry, hardware_service=hw_service, repository=repo
    )

    from app.core.capabilities import CapabilityDiscoveryService

    app.state.settings = settings
    app.state.db = db
    app.state.repository = repo
    app.state.executor = executor
    app.state.capability_service = CapabilityDiscoveryService(settings, executor)  # type: ignore[arg-type]
    app.state.registry = registry
    app.state.hardware_service = hw_service
    app.state.orchestrator = orchestrator

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    await db.close()


async def test_health_and_capabilities_endpoints(api_client: httpx.AsyncClient):
    health = await api_client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    caps = await api_client.get("/api/system/capabilities")
    assert caps.status_code == 200
    assert "registered_tools" in caps.json()


async def test_hardware_endpoints(api_client: httpx.AsyncClient):
    for path in (
        "/api/hardware/overview",
        "/api/hardware/cpu",
        "/api/hardware/memory",
        "/api/hardware/storage",
        "/api/hardware/gpu",
        "/api/hardware/motherboard",
    ):
        resp = await api_client.get(path)
        assert resp.status_code == 200, f"Failed {path}: {resp.text}"


async def test_chat_endpoint_and_history(api_client: httpx.AsyncClient):
    resp = await api_client.post("/api/chat", json={"message": "Which CPU do I have?"})
    assert resp.status_code == 200
    data = resp.json()
    assert "AMD Ryzen 7 7840U" in data["answer"]
    assert data["tool_calls"][0]["tool_name"] == "get_cpu_info"

    hist = await api_client.get(f"/api/chat/history/{data['session_id']}")
    assert hist.status_code == 200
    assert len(hist.json()["messages"]) == 2
