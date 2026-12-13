"""Repository for conversation history and hardware cache persistence."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, select

from app.schemas.chat import ConversationMessageSchema, ToolCallRecord
from app.storage.database import (
    ConversationMessage,
    ConversationSession,
    DatabaseManager,
    HardwareCacheEntry,
)


class StorageRepository:
    """Async repository encapsulating SQLite reads and writes."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    async def ensure_session(self, session_id: str) -> None:
        """Create conversation session if it does not exist."""
        async with self.db.session_factory() as session:
            existing = await session.get(ConversationSession, session_id)
            if existing is None:
                session.add(ConversationSession(id=session_id))
                await session.commit()

    async def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tool_calls: list[ToolCallRecord] | None = None,
    ) -> ConversationMessageSchema:
        """Persist a chat message and optional tool call audit records."""
        await self.ensure_session(session_id)
        serialized_tools = json.dumps([tc.model_dump(mode="json") for tc in (tool_calls or [])])

        async with self.db.session_factory() as session:
            msg = ConversationMessage(
                session_id=session_id,
                role=role,
                content=content,
                tool_calls_json=serialized_tools,
            )
            session.add(msg)
            await session.commit()
            await session.refresh(msg)
            return ConversationMessageSchema(
                id=msg.id,
                role=msg.role,
                content=msg.content,
                tool_calls=tool_calls or [],
                created_at=msg.created_at,
            )

    async def get_messages(
        self, session_id: str, limit: int = 30
    ) -> list[ConversationMessageSchema]:
        """Return recent messages for a session in chronological order."""
        async with self.db.session_factory() as session:
            stmt = (
                select(ConversationMessage)
                .where(ConversationMessage.session_id == session_id)
                .order_by(ConversationMessage.id.asc())
                .limit(limit)
            )
            rows = (await session.scalars(stmt)).all()
            result: list[ConversationMessageSchema] = []
            for row in rows:
                try:
                    raw_tools = json.loads(row.tool_calls_json or "[]")
                    parsed_tools = [ToolCallRecord(**item) for item in raw_tools]
                except (json.JSONDecodeError, ValueError):
                    parsed_tools = []
                result.append(
                    ConversationMessageSchema(
                        id=row.id,
                        role=row.role,
                        content=row.content,
                        tool_calls=parsed_tools,
                        created_at=row.created_at,
                    )
                )
            return result

    async def delete_session(self, session_id: str) -> bool:
        """Delete a conversation session and its messages."""
        async with self.db.session_factory() as session:
            stmt = delete(ConversationSession).where(ConversationSession.id == session_id)
            res = await session.execute(stmt)
            await session.commit()
            return (res.rowcount or 0) > 0

    async def get_cached_hardware(
        self, tool_name: str, ttl_seconds: int
    ) -> dict[str, Any] | None:
        """Return cached hardware JSON if within TTL, else None."""
        if ttl_seconds <= 0:
            return None
        async with self.db.session_factory() as session:
            entry = await session.get(HardwareCacheEntry, tool_name)
            if entry is None:
                return None
            collected = entry.collected_at
            if collected.tzinfo is None:
                collected = collected.replace(tzinfo=UTC)
            if datetime.now(UTC) - collected > timedelta(seconds=ttl_seconds):
                return None
            try:
                return json.loads(entry.payload_json)
            except json.JSONDecodeError:
                return None

    async def set_cached_hardware(self, tool_name: str, payload: dict[str, Any]) -> None:
        """Upsert hardware inspection result in SQLite cache."""
        serialized = json.dumps(payload, default=str)
        now = datetime.now(UTC)
        async with self.db.session_factory() as session:
            entry = await session.get(HardwareCacheEntry, tool_name)
            if entry is None:
                entry = HardwareCacheEntry(
                    tool_name=tool_name,
                    payload_json=serialized,
                    collected_at=now,
                )
                session.add(entry)
            else:
                entry.payload_json = serialized
                entry.collected_at = now
            await session.commit()
