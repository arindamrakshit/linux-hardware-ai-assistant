"""Pydantic schemas for conversational chat endpoints."""

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class ToolCallRecord(BaseModel):
    """Audit record of a single hardware tool invocation during a turn."""

    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: str
    sources: list[str] = Field(default_factory=list)
    verified: bool = False
    cached: bool = False
    duration_ms: float = 0.0
    error: str | None = None


class ChatRequest(BaseModel):
    """Incoming user chat message."""

    message: str = Field(..., min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, max_length=128)
    refresh_hardware: bool = False


class ChatResponse(BaseModel):
    """Assistant response with provenance and tool execution metadata."""

    session_id: str
    answer: str
    model_used: str
    provider: str
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ConversationMessageSchema(BaseModel):
    """Persisted message in a conversation session."""

    id: int
    role: str
    content: str
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    created_at: datetime


class ConversationHistoryResponse(BaseModel):
    """Full conversation history for a session."""

    session_id: str
    messages: list[ConversationMessageSchema] = Field(default_factory=list)
