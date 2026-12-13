"""Chat API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.exceptions import LLMServiceError
from app.orchestrator.assistant import HardwareAssistantOrchestrator
from app.schemas.chat import ChatRequest, ChatResponse, ConversationHistoryResponse
from app.storage.repository import StorageRepository

router = APIRouter(prefix="/api/chat", tags=["chat"])


def get_orchestrator(request: Request) -> HardwareAssistantOrchestrator:
    return request.app.state.orchestrator


def get_repository(request: Request) -> StorageRepository:
    return request.app.state.repository


@router.post("", response_model=ChatResponse)
async def post_chat(
    body: ChatRequest,
    orchestrator: HardwareAssistantOrchestrator = Depends(get_orchestrator),
) -> ChatResponse:
    """Send a natural-language hardware question and receive a grounded answer."""
    try:
        return await orchestrator.handle_message(
            user_message=body.message,
            session_id=body.session_id,
            refresh_hardware=body.refresh_hardware,
        )
    except LLMServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


@router.get("/history/{session_id}", response_model=ConversationHistoryResponse)
async def get_chat_history(
    session_id: str,
    repo: StorageRepository = Depends(get_repository),
) -> ConversationHistoryResponse:
    """Retrieve persisted conversation history for a session."""
    messages = await repo.get_messages(session_id)
    return ConversationHistoryResponse(session_id=session_id, messages=messages)


@router.delete("/history/{session_id}")
async def delete_chat_history(
    session_id: str,
    repo: StorageRepository = Depends(get_repository),
) -> dict[str, bool]:
    """Delete a conversation session."""
    deleted = await repo.delete_session(session_id)
    return {"deleted": deleted}
