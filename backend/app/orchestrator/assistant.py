"""Multi-turn conversational orchestrator with tool calling and anti-hallucination."""

import json
import uuid
from typing import Any

from app.core.exceptions import UnauthorizedToolError
from app.orchestrator.prompts import SYSTEM_PROMPT
from app.schemas.chat import ChatResponse, ToolCallRecord
from app.services.hardware_service import HardwareService
from app.services.llm_service import LLMProvider
from app.storage.repository import StorageRepository
from app.tools.registry import ToolRegistry

MAX_TOOL_ROUNDS = 4


class HardwareAssistantOrchestrator:
    """Coordinates multi-turn conversation, tool execution, and grounded responses."""

    def __init__(
        self,
        llm: LLMProvider,
        registry: ToolRegistry,
        hardware_service: HardwareService,
        repository: StorageRepository,
    ) -> None:
        self.llm = llm
        self.registry = registry
        self.hardware_service = hardware_service
        self.repository = repository

    async def handle_message(
        self,
        user_message: str,
        session_id: str | None = None,
        refresh_hardware: bool = False,
    ) -> ChatResponse:
        """Process a user question through tool-calling LLM orchestration."""
        sid = session_id or str(uuid.uuid4())
        history = await self.repository.get_messages(sid, limit=20)

        messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        for item in history:
            messages.append({"role": item.role, "content": item.content})
        messages.append({"role": "user", "content": user_message})

        await self.repository.add_message(sid, role="user", content=user_message)

        tool_schemas = self.registry.get_llm_tool_schemas()
        executed_records: list[ToolCallRecord] = []
        warnings: list[str] = []
        final_answer = ""
        model_used = ""
        provider = self.llm.provider_name

        for _round in range(MAX_TOOL_ROUNDS):
            llm_resp = await self.llm.chat(messages=messages, tools=tool_schemas)
            model_used = llm_resp.model
            provider = llm_resp.provider

            if not llm_resp.tool_calls:
                final_answer = llm_resp.content
                break

            # Record assistant tool-call message in context
            messages.append(
                {
                    "role": "assistant",
                    "content": llm_resp.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.name,
                                "arguments": tc.arguments,
                            },
                        }
                        for tc in llm_resp.tool_calls
                    ],
                }
            )

            for tc in llm_resp.tool_calls:
                try:
                    payload, record = await self.hardware_service.run_tool(
                        tc.name,
                        arguments=tc.arguments,
                        force_refresh=refresh_hardware,
                    )
                    executed_records.append(record)
                    if not record.verified:
                        warnings.append(
                            f"Tool '{tc.name}' returned status '{record.status}'."
                        )
                    tool_content = json.dumps(payload, default=str)
                except UnauthorizedToolError as exc:
                    err_msg = str(exc)
                    warnings.append(err_msg)
                    executed_records.append(
                        ToolCallRecord(
                            tool_name=tc.name,
                            arguments=tc.arguments,
                            status="unauthorized",
                            verified=False,
                            error=err_msg,
                        )
                    )
                    tool_content = json.dumps({"error": err_msg, "verified": False})

                messages.append(
                    {
                        "role": "tool",
                        "name": tc.name,
                        "tool_call_id": tc.id,
                        "content": tool_content,
                    }
                )
        else:
            # Exhausted MAX_TOOL_ROUNDS; request final grounded summary without tools
            llm_resp = await self.llm.chat(messages=messages, tools=None)
            final_answer = llm_resp.content
            model_used = llm_resp.model
            provider = llm_resp.provider

        if not final_answer:
            final_answer = (
                "I could not generate a complete response from the available hardware data."
            )

        await self.repository.add_message(
            sid,
            role="assistant",
            content=final_answer,
            tool_calls=executed_records,
        )

        return ChatResponse(
            session_id=sid,
            answer=final_answer,
            model_used=model_used,
            provider=provider,
            tool_calls=executed_records,
            warnings=warnings,
        )
