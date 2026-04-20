import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.chat_models import (
    ChatHistoryMessage,
    ChatHistoryResponse,
    ChatMessageRequest,
    ChatMessageResponse,
    ChatSessionListResponse,
    ChatSessionResponse,
)
from swarm.database.models.user import User

router = APIRouter(prefix="/chat")


async def _validate_session_ownership(request: Request, session_id: str, user: User) -> dict:
    redis_store = request.app.state.redis_store
    session_data = await redis_store.get_session(session_id)
    if session_data is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )
    if session_data.get("user_id") != str(user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )
    return session_data


@router.post(
    "/session",
    response_model=ChatSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_session(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    redis_store = request.app.state.redis_store
    session_id = f"web:{uuid.uuid4()}"
    now = datetime.now(timezone.utc)

    session_data = {
        "user_id": str(current_user.id),
        "created_at": now.isoformat(),
    }
    await redis_store.create_session(session_id, session_data)
    await redis_store.add_user_session(str(current_user.id), session_id)

    logging.info(
        "Chat session created: session_id=%s, user_id=%s",
        session_id,
        current_user.id,
    )

    return ChatSessionResponse(session_id=session_id, created_at=now)


@router.get("/sessions", response_model=ChatSessionListResponse)
async def list_sessions(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    redis_store = request.app.state.redis_store
    entries = await redis_store.get_user_sessions(str(current_user.id))

    sessions: list[ChatSessionResponse] = []
    for entry in entries:
        session_data = await redis_store.get_session(entry["session_id"])
        if session_data is None:
            continue
        created_at = datetime.fromisoformat(session_data["created_at"])
        sessions.append(
            ChatSessionResponse(
                session_id=entry["session_id"],
                created_at=created_at,
            )
        )

    return ChatSessionListResponse(sessions=sessions)


@router.get("/history/{session_id}", response_model=ChatHistoryResponse)
async def get_history(
    session_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    await _validate_session_ownership(request, session_id, current_user)
    redis_store = request.app.state.redis_store

    raw_messages = await redis_store.get_messages(session_id)
    current_agent = await redis_store.get_current_agent(session_id)

    messages = [
        ChatHistoryMessage(
            type=msg.get("type", "unknown"),
            content=msg.get("content", ""),
            timestamp=msg.get("timestamp"),
            agent_name=msg.get("name"),
        )
        for msg in raw_messages
    ]

    return ChatHistoryResponse(
        session_id=session_id,
        messages=messages,
        current_agent=current_agent,
    )


@router.post("/message", response_model=ChatMessageResponse)
async def send_message(
    body: ChatMessageRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    await _validate_session_ownership(request, body.session_id, current_user)
    conversation_service = request.app.state.conversation_service

    result = await conversation_service.handle_web_message(body.session_id, body.message)

    return ChatMessageResponse(
        agent_name=result["agent_name"],
        content=result["content"],
        classification=result["classification"],
        session_id=result["session_id"],
        timestamp=datetime.now(timezone.utc),
        transfer_occurred=result["transfer_occurred"],
    )


@router.delete(
    "/session/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_session(
    session_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    await _validate_session_ownership(request, session_id, current_user)
    redis_store = request.app.state.redis_store

    await redis_store.delete_conversation(session_id)
    await redis_store.remove_user_session(str(current_user.id), session_id)

    logging.info(
        "Chat session deleted: session_id=%s, user_id=%s",
        session_id,
        current_user.id,
    )
