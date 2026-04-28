import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse, StreamingResponse

from swarm.agents.errors import AgentExecutionError
from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.chat_models import (
    ChatErrorPayload,
    ChatErrorResponse,
    ChatHistoryMessage,
    ChatHistoryResponse,
    ChatMessageRequest,
    ChatMessageResponse,
    ChatSessionListResponse,
    ChatSessionResponse,
    CreateSessionRequest,
    RenameSessionRequest,
)
from swarm.database.models.user import User

router = APIRouter(prefix="/chat")


def _derive_title(message: str, max_length: int = 50) -> str:
    text = message.strip()
    if len(text) <= max_length:
        return text
    truncated = text[:max_length]
    last_space = truncated.rfind(" ")
    return truncated[:last_space] if last_space > 0 else truncated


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
    body: Optional[CreateSessionRequest] = None,
    current_user: User = Depends(get_current_user),
):
    redis_store = request.app.state.redis_store
    session_id = f"web-{uuid.uuid4()}"
    now = datetime.now(timezone.utc)

    session_data = {
        "user_id": str(current_user.id),
        "created_at": now.isoformat(),
        "title": body.title if body else None,
    }
    await redis_store.create_session(session_id, session_data)
    await redis_store.add_user_session(str(current_user.id), session_id)

    logging.info(
        "Chat session created: session_id=%s, user_id=%s",
        session_id,
        current_user.id,
    )

    return ChatSessionResponse(
        session_id=session_id,
        created_at=now,
        title=body.title if body else None,
    )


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
                title=session_data.get("title"),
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
            disabled_agent=(msg.get("additional_kwargs") or {}).get("disabled_agent"),
        )
        for msg in raw_messages
    ]

    return ChatHistoryResponse(
        session_id=session_id,
        messages=messages,
        current_agent=current_agent,
    )


@router.post(
    "/message",
    response_model=ChatMessageResponse,
    responses={
        500: {"model": ChatErrorResponse},
        502: {"model": ChatErrorResponse},
        504: {"model": ChatErrorResponse},
    },
)
async def send_message(
    body: ChatMessageRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    session_data = await _validate_session_ownership(request, body.session_id, current_user)
    redis_store = request.app.state.redis_store
    conversation_service = request.app.state.conversation_service

    session_title: Optional[str] = None
    if session_data.get("title") is None:
        session_title = _derive_title(body.message)
        await redis_store.update_session_title(body.session_id, session_title)

    try:
        result = await conversation_service.handle_web_message(body.session_id, body.message, user_id=current_user.id)
    except AgentExecutionError as exc:
        logging.warning(
            "Chat send_message: agent error code=%s session_id=%s",
            exc.code,
            body.session_id,
        )
        envelope = ChatErrorResponse(
            error=ChatErrorPayload(
                code=exc.code,
                message=str(exc),
                retriable=exc.retriable,
            )
        )
        return JSONResponse(
            status_code=exc.http_status,
            content=envelope.model_dump(),
        )

    return ChatMessageResponse(
        agent_name=result["agent_name"],
        content=result["content"],
        classification=result["classification"],
        session_id=result["session_id"],
        timestamp=datetime.now(timezone.utc),
        transfer_occurred=result["transfer_occurred"],
        session_title=session_title,
        disabled_agent=result.get("disabled_agent"),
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


@router.patch(
    "/session/{session_id}/title",
    response_model=ChatSessionResponse,
)
async def rename_session(
    session_id: str,
    body: RenameSessionRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    session_data = await _validate_session_ownership(request, session_id, current_user)
    redis_store = request.app.state.redis_store

    await redis_store.update_session_title(session_id, body.title)

    return ChatSessionResponse(
        session_id=session_id,
        created_at=datetime.fromisoformat(session_data["created_at"]),
        title=body.title,
    )


def _format_sse(event_name: str, data: dict) -> bytes:
    # Server-Sent Events frame: "event: <name>\ndata: <json>\n\n".
    payload = json.dumps(data, separators=(",", ":"), default=str)
    return f"event: {event_name}\ndata: {payload}\n\n".encode("utf-8")


@router.post("/stream")
async def stream_message(
    body: ChatMessageRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """Streaming counterpart of :func:`send_message`.

    Emits ordered SSE events (`ack`, `router`, `agent_message`, `done`,
    `error`) so the UI can show live progress. Persistence is identical to
    the non-streaming endpoint and is handled by
    ``ConversationService.stream_web_message``.
    """
    session_data = await _validate_session_ownership(request, body.session_id, current_user)
    redis_store = request.app.state.redis_store
    conversation_service = request.app.state.conversation_service

    session_title: Optional[str] = None
    if session_data.get("title") is None:
        session_title = _derive_title(body.message)
        await redis_store.update_session_title(body.session_id, session_title)

    async def _event_source():
        if session_title is not None:
            yield _format_sse(
                "session_title",
                {"session_id": body.session_id, "title": session_title},
            )
        try:
            async for event in conversation_service.stream_web_message(
                body.session_id, body.message, user_id=current_user.id
            ):
                yield _format_sse(event["event"], event["data"])
        except Exception as exc:  # safety net; service emits its own error event
            logging.exception(
                "Chat stream_message: unexpected exception leaked from service",
                extra={"session_id": body.session_id},
            )
            yield _format_sse(
                "error",
                {
                    "code": "agent_failed",
                    "message": str(exc) or "Streaming failed",
                    "retriable": True,
                },
            )

    return StreamingResponse(
        _event_source(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
