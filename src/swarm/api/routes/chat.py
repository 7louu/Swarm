import asyncio
import json
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse, StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage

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
    PendingInterrupt,
    RenameSessionRequest,
    ResumeRequest,
)
from swarm.api.services.conversation import _extract_pending_interrupt, _trail_to_wire
from swarm.database.models.user import User

router = APIRouter(prefix="/chat")

_SESSION_ID_RE = re.compile(r"^[a-zA-Z0-9:._-]{1,100}$")


def _derive_title(message: str, max_length: int = 50) -> str:
    text = message.strip()
    if len(text) <= max_length:
        return text
    truncated = text[:max_length]
    last_space = truncated.rfind(" ")
    return truncated[:last_space] if last_space > 0 else truncated


async def _validate_session_ownership(request: Request, session_id: str, user: User) -> dict:
    if not _SESSION_ID_RE.match(session_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid session ID format",
        )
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

    if not entries:
        return ChatSessionListResponse(sessions=[])

    session_ids = [e["session_id"] for e in entries]
    session_data_list = await redis_store.get_sessions_batch(session_ids)

    stale_ids: list[str] = []
    sessions: list[ChatSessionResponse] = []
    for entry, session_data in zip(entries, session_data_list):
        if session_data is None:
            # Session hash expired naturally (TTL) — prune the sorted-set
            stale_ids.append(entry["session_id"])
            continue
        created_at = datetime.fromisoformat(session_data["created_at"])
        sessions.append(
            ChatSessionResponse(
                session_id=entry["session_id"],
                created_at=created_at,
                title=session_data.get("title"),
            )
        )

    if stale_ids:
        await redis_store.remove_user_sessions_batch(str(current_user.id), stale_ids)

    return ChatSessionListResponse(sessions=sessions)


@router.get("/history/{session_id}", response_model=ChatHistoryResponse)
async def get_history(
    session_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    await _validate_session_ownership(request, session_id, current_user)

    # Load conversation state from the LangGraph checkpointer
    agent_graph = request.app.state.agent_graph
    snap = await agent_graph.aget_state({"configurable": {"thread_id": session_id, "checkpoint_ns": ""}})
    values = getattr(snap, "values", None) or {}
    if not values:
        return ChatHistoryResponse(
            session_id=session_id,
            messages=[],
            current_agent=None,
            pending_interrupt=None,
        )

    raw_messages: list = values.get("messages") or []
    current_agent = values.get("current_agent")
    agent_trail = values.get("agent_trail") or []
    wire_trail = _trail_to_wire(agent_trail)

    messages: list[ChatHistoryMessage] = []
    for raw in raw_messages:
        if isinstance(raw, HumanMessage):
            wire_type = "user"
        elif isinstance(raw, AIMessage):
            wire_type = "assistant"
        else:
            # SystemMessage, ToolMessage, etc. are internal and never
            # surfaced to the chat UI.
            continue
        extras = getattr(raw, "additional_kwargs", None) or {}
        ts = extras.get("timestamp")
        messages.append(
            ChatHistoryMessage(
                type=wire_type,
                content=raw.content if isinstance(raw.content, str) else str(raw.content),
                timestamp=ts,
                agent_name=getattr(raw, "name", None),
                disabled_agent=extras.get("disabled_agent") if wire_type == "assistant" else None,
                trail=None,
            )
        )

    # Surface the per-conversation trail on the most recent assistant
    if wire_trail:
        for msg in reversed(messages):
            if msg.type == "assistant":
                msg.trail = wire_trail
                break

    pending_dict = _extract_pending_interrupt(snap)
    pending_interrupt: Optional[PendingInterrupt] = None
    if pending_dict is not None:
        pending_interrupt = PendingInterrupt(
            question=str(pending_dict.get("question", "")),
            hop=pending_dict.get("hop"),
        )

    return ChatHistoryResponse(
        session_id=session_id,
        messages=messages,
        current_agent=current_agent,
        pending_interrupt=pending_interrupt,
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

    raw_ts = result.get("timestamp")
    response_ts = datetime.fromisoformat(raw_ts) if raw_ts else datetime.now(timezone.utc)

    return ChatMessageResponse(
        agent_name=result["agent_name"],
        content=result["content"],
        session_id=result["session_id"],
        timestamp=response_ts,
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

    # Wipe Redis session metadata + the user's session-index entry.
    await redis_store.delete_session(session_id)
    await redis_store.remove_user_session(str(current_user.id), session_id)

    # Wipe LangGraph checkpointer state.
    checkpointer = getattr(request.app.state, "checkpointer", None)
    if checkpointer is not None:
        try:
            await checkpointer.adelete_thread(session_id)
        except Exception as exc:
            logging.warning(
                "Chat delete_session: checkpointer adelete_thread failed: %s",
                exc,
                extra={"session_id": session_id},
            )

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
    session_data = await _validate_session_ownership(request, body.session_id, current_user)
    redis_store = request.app.state.redis_store
    conversation_service = request.app.state.conversation_service

    session_title: Optional[str] = None
    if session_data.get("title") is None:
        session_title = _derive_title(body.message)
        await redis_store.update_session_title(body.session_id, session_title)

    async def _event_source():
        turn_registry = request.app.state.turn_registry
        turn_registry.register(body.session_id, asyncio.current_task())
        try:
            if session_title is not None:
                yield _format_sse(
                    "session_title",
                    {"session_id": body.session_id, "title": session_title},
                )
            async for event in conversation_service.stream_web_message(
                body.session_id, body.message, user_id=current_user.id
            ):
                yield _format_sse(event["event"], event["data"])
        except asyncio.CancelledError:
            logging.info(
                "Chat stream_message: turn cancelled",
                extra={"session_id": body.session_id},
            )
            raise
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
        finally:
            turn_registry.deregister(body.session_id)

    return StreamingResponse(
        _event_source(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.post("/resume")
async def resume_message(
    body: ResumeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    await _validate_session_ownership(request, body.session_id, current_user)
    agent_graph = request.app.state.agent_graph
    conversation_service = request.app.state.conversation_service

    snap = await agent_graph.aget_state({"configurable": {"thread_id": body.session_id, "checkpoint_ns": ""}})
    if _extract_pending_interrupt(snap) is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No pending interrupt for this session",
        )

    async def _event_source():
        turn_registry = request.app.state.turn_registry
        turn_registry.register(body.session_id, asyncio.current_task())
        try:
            async for event in conversation_service.resume_web_message(
                body.session_id, body.user_response, user_id=current_user.id
            ):
                yield _format_sse(event["event"], event["data"])
        except asyncio.CancelledError:
            logging.info(
                "Chat resume_message: turn cancelled",
                extra={"session_id": body.session_id},
            )
            raise
        except Exception as exc:
            logging.exception(
                "Chat resume_message: unexpected exception leaked from service",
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
        finally:
            turn_registry.deregister(body.session_id)

    return StreamingResponse(
        _event_source(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
