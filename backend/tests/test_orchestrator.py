"""Tests for LLM orchestrator: tool selection, anti-hallucination, and multi-turn memory."""

from collections.abc import Sequence
from typing import Any

import pytest

from app.core.config import Settings
from app.orchestrator.assistant import HardwareAssistantOrchestrator
from app.security.executor import CommandExecutionResult
from app.services.hardware_service import HardwareService
from app.services.llm_service import LLMProvider, LLMResponse, LLMToolCall
from app.storage.database import DatabaseManager
from app.storage.repository import StorageRepository
from app.tools.hardware_tools import HardwareTools
from app.tools.registry import ToolRegistry
from tests.conftest import FakeExecutor


class ScriptedLLMProvider(LLMProvider):
    """Deterministic scripted LLM provider for testing tool calling and multi-turn flow."""

    provider_name = "mock-ollama"

    def __init__(self, responses: Sequence[LLMResponse]) -> None:
        self._responses = list(responses)
        self.recorded_messages: list[list[dict[str, Any]]] = []

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        self.recorded_messages.append(messages)
        return self._responses.pop(0)


@pytest.fixture
async def repo(tmp_path):
    db = DatabaseManager(f"sqlite+aiosqlite:///{tmp_path}/test.db")
    await db.init_db()
    yield StorageRepository(db)
    await db.close()


async def test_orchestrator_tool_selection_and_multi_turn(repo: StorageRepository):
    executor = FakeExecutor()
    tools = HardwareTools(executor)  # type: ignore[arg-type]
    registry = ToolRegistry(tools)
    settings = Settings(database_url="sqlite+aiosqlite:///:memory:")
    hw_service = HardwareService(registry=registry, repository=repo, settings=settings)

    llm = ScriptedLLMProvider(
        [
            # Turn 1: User asks about RAM -> LLM calls get_memory_summary
            LLMResponse(
                content="",
                tool_calls=[LLMToolCall(id="c1", name="get_memory_summary")],
                model="qwen2.5:7b-instruct",
                provider="ollama",
            ),
            LLMResponse(
                content="Your system has 15.62 GB of total RAM (with 9.62 GB available).",
                model="qwen2.5:7b-instruct",
                provider="ollama",
            ),
            # Turn 2: Follow-up "Can I upgrade it?" -> LLM calls get_memory_topology
            LLMResponse(
                content="",
                tool_calls=[LLMToolCall(id="c2", name="get_memory_topology")],
                model="qwen2.5:7b-instruct",
                provider="ollama",
            ),
            LLMResponse(
                content="Yes, 1 of 2 SODIMM slots is empty and max supported capacity is 64 GB.",
                model="qwen2.5:7b-instruct",
                provider="ollama",
            ),
        ]
    )

    orchestrator = HardwareAssistantOrchestrator(
        llm=llm, registry=registry, hardware_service=hw_service, repository=repo
    )

    r1 = await orchestrator.handle_message("How much RAM do I have?")
    assert r1.tool_calls[0].tool_name == "get_memory_summary"
    assert r1.tool_calls[0].verified is True

    r2 = await orchestrator.handle_message("Can I upgrade it?", session_id=r1.session_id)
    assert r2.tool_calls[0].tool_name == "get_memory_topology"
    assert r2.session_id == r1.session_id

    # Verify Turn 2 included Turn 1 conversation history in LLM prompt
    turn2_first_prompt = llm.recorded_messages[2]
    contents = [m["content"] for m in turn2_first_prompt]
    assert "How much RAM do I have?" in contents


async def test_orchestrator_rejects_unauthorized_llm_tool_call(repo: StorageRepository):
    executor = FakeExecutor()
    tools = HardwareTools(executor)  # type: ignore[arg-type]
    registry = ToolRegistry(tools)
    settings = Settings(database_url="sqlite+aiosqlite:///:memory:")
    hw_service = HardwareService(registry=registry, repository=repo, settings=settings)

    llm = ScriptedLLMProvider(
        [
            LLMResponse(
                content="",
                tool_calls=[LLMToolCall(id="bad", name="execute_shell", arguments={"cmd": "id"})],
                model="qwen2.5:7b-instruct",
                provider="ollama",
            ),
            LLMResponse(
                content="I cannot execute arbitrary shell commands; only predefined tools are allowed.",
                model="qwen2.5:7b-instruct",
                provider="ollama",
            ),
        ]
    )

    orchestrator = HardwareAssistantOrchestrator(
        llm=llm, registry=registry, hardware_service=hw_service, repository=repo
    )
    res = await orchestrator.handle_message("Run id in bash")
    assert res.tool_calls[0].status == "unauthorized"
    assert res.tool_calls[0].verified is False
    assert len(res.warnings) == 1


async def test_orchestrator_records_warning_when_tool_unverified(repo: StorageRepository):
    executor = FakeExecutor(
        overrides={
            "dmidecode_memory": CommandExecutionResult(
                command_id="dmidecode_memory",
                executable="dmidecode",
                status="permission_denied",
                error="Insufficient permissions.",
            )
        }
    )
    tools = HardwareTools(executor)  # type: ignore[arg-type]
    registry = ToolRegistry(tools)
    settings = Settings(database_url="sqlite+aiosqlite:///:memory:")
    hw_service = HardwareService(registry=registry, repository=repo, settings=settings)

    llm = ScriptedLLMProvider(
        [
            LLMResponse(
                content="",
                tool_calls=[LLMToolCall(id="c1", name="get_memory_topology")],
                model="qwen2.5:7b-instruct",
                provider="ollama",
            ),
            LLMResponse(
                content="I cannot verify your maximum RAM capacity because dmidecode lacks permissions.",
                model="qwen2.5:7b-instruct",
                provider="ollama",
            ),
        ]
    )

    orchestrator = HardwareAssistantOrchestrator(
        llm=llm, registry=registry, hardware_service=hw_service, repository=repo
    )
    res = await orchestrator.handle_message("What is my max supported RAM?")
    assert res.tool_calls[0].status == "permission_denied"
    assert res.tool_calls[0].verified is False
    assert any("permission_denied" in w for w in res.warnings)
