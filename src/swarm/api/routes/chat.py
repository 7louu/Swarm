import asyncio
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from langchain_core.messages import AIMessage, HumanMessage

from swarm.api.auth.dependencies import (
    WS_POLICY_VIOLATION,
    WsAuthError,
    get_current_user,
    get_current_user_ws,
)
from swarm.api.models.chat_models import (
    ChatHistoryMessage,
    ChatHistoryResponse,
    ChatSessionListResponse,
    ChatSessionResponse,
    CreateSessionRequest,
    PendingInterrupt,
    RenameSessionRequest,
)
from swarm.api.services.conversation import _extract_pending_interrupt, _trail_to_wire
from swarm.database.models.user import User
from swarm.database.session import get_session

router = APIRouter(prefix="/chat")

_SESSION_ID_RE = re.compile(r"^[a-zA-Z0-9:._-]{1,100}$")


def _derive_title(message: str, max_length: int = 50) -> str:
    text = message.strip()
    if len(text) <= max_length:
        return text
    truncated = text[:max_length]
    last_space = truncated.rfind(" ")
    return truncated[:last_space] if last_space > 0 else truncated


async def _check_session_ownership(redis_store, session_id: str, user: User) -> dict:
    if not _SESSION_ID_RE.match(session_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid session ID format",
        )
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


async def _validate_session_ownership(request: Request, session_id: str, user: User) -> dict:
    return await _check_session_ownership(request.app.state.redis_store, session_id, user)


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
                trail=extras.get("trail"),
                tool_calls=extras.get("tool_calls_made"),
            )
        )

    # For any assistant message that doesn't yet have a per-message trail
    # (older turns written before trail persistence was added), fall back to
    # surfacing the full session trail on the most recent assistant message.
    has_per_msg_trail = any(m.trail is not None for m in messages if m.type == "assistant")
    if not has_per_msg_trail and wire_trail:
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


WS_HEARTBEAT_INTERVAL = 30.0


async def _ws_send(websocket: WebSocket, event: str, data: dict) -> None:
    try:
        await websocket.send_json({"event": event, "data": data})
    except Exception as exc:
        logging.debug("WS send failed (peer likely disconnected): %s", exc)


async def _ws_heartbeat(websocket: WebSocket, interval: float) -> None:
    try:
        while True:
            await asyncio.sleep(interval)
            await websocket.send_json({"event": "ping", "data": {}})
    except (asyncio.CancelledError, WebSocketDisconnect):
        raise
    except Exception as exc:
        logging.debug("WS heartbeat ended: %s", exc)


async def _ws_run_turn(
    websocket: WebSocket,
    *,
    session_id: str,
    user_id,
    is_resume: bool,
    content: str,
    conversation_service,
    turn_registry,
    pending_session_title: Optional[str],
) -> None:
    turn_registry.register(session_id, asyncio.current_task())
    try:
        if pending_session_title is not None:
            await _ws_send(
                websocket,
                "session_title",
                {"session_id": session_id, "title": pending_session_title},
            )
        if is_resume:
            stream = conversation_service.resume_web_message(session_id, content, user_id=user_id)
        else:
            stream = conversation_service.stream_web_message(session_id, content, user_id=user_id)
        async for event in stream:
            try:
                await websocket.send_json({"event": event["event"], "data": event["data"]})
            except WebSocketDisconnect:
                # Client disconnected while we were mid-stream. Clean the
                # service generator so _stream_supervisor_mode can finish its
                # execution (state writes, trail persistence, _write_message_logs)
                # without the generator being closed prematurely — which would
                # surface as a false error in LangSmith even though the graph
                # work completed successfully.
                logging.info(
                    "WS chat: client disconnected mid-stream; cleaning service generator",
                    extra={"session_id": session_id},
                )
                async for _ in stream:
                    pass
                return
    except asyncio.CancelledError:
        logging.info(
            "WS chat: turn cancelled",
            extra={"session_id": session_id},
        )
        raise
    except WebSocketDisconnect:
        logging.info(
            "WS chat: client disconnected before or between events",
            extra={"session_id": session_id},
        )
    except Exception:
        logging.exception(
            "WS chat: unexpected exception leaked from service",
            extra={"session_id": session_id},
        )
        await _ws_send(
            websocket,
            "error",
            {
                "code": "agent_failed",
                "message": "An unexpected error occurred. Please try again.",
                "retriable": True,
            },
        )
    finally:
        turn_registry.deregister(session_id)


async def _ws_run_dismiss(
    websocket: WebSocket,
    *,
    session_id: str,
    user_id,
    conversation_service,
    turn_registry,
) -> None:
    turn_registry.register(session_id, asyncio.current_task())
    try:
        async for event in conversation_service.cancel_interrupt(session_id, user_id=user_id):
            await websocket.send_json({"event": event["event"], "data": event["data"]})
    except asyncio.CancelledError:
        logging.info(
            "WS chat: dismiss cancelled",
            extra={"session_id": session_id},
        )
        raise
    except Exception:
        logging.exception(
            "WS chat: dismiss failed",
            extra={"session_id": session_id},
        )
        await _ws_send(
            websocket,
            "error",
            {
                "code": "dismiss_failed",
                "message": "Could not dismiss the interrupt. Please try again.",
                "retriable": True,
            },
        )
    finally:
        turn_registry.deregister(session_id)


@router.websocket("/ws/{session_id}")
async def ws_chat(
    websocket: WebSocket,
    session_id: str,
    db_session=Depends(get_session),
) -> None:
    # Auth + ownership BEFORE accept(). FastAPI delivers the handshake
    # cookies via `websocket.cookies` regardless of accept timing.
    if not _SESSION_ID_RE.match(session_id):
        await websocket.close(code=WS_POLICY_VIOLATION, reason="Invalid session ID format")
        return

    redis_store = websocket.app.state.redis_store
    conversation_service = websocket.app.state.conversation_service
    turn_registry = websocket.app.state.turn_registry
    agent_graph = websocket.app.state.agent_graph

    try:
        user = await get_current_user_ws(websocket, db_session)
    except WsAuthError as exc:
        await websocket.close(code=WS_POLICY_VIOLATION, reason=exc.reason)
        return

    try:
        session_data = await _check_session_ownership(redis_store, session_id, user)
    except HTTPException as exc:
        await websocket.close(code=WS_POLICY_VIOLATION, reason=str(exc.detail))
        return

    await websocket.accept()
    logging.info(
        "WS chat: connected",
        extra={"session_id": session_id, "user_id": str(user.id)},
    )

    heartbeat_task: Optional[asyncio.Task] = asyncio.create_task(_ws_heartbeat(websocket, WS_HEARTBEAT_INTERVAL))
    turn_task: Optional[asyncio.Task] = None
    # Mutable container so we can mutate the title across turns; first
    # turn derives a title if none is set yet.
    current_title: Optional[str] = session_data.get("title")

    try:
        while True:
            try:
                payload = await websocket.receive_json()
            except WebSocketDisconnect:
                raise
            except Exception as exc:
                # Malformed JSON or non-text frame; tell the client and
                # keep the connection open.
                await _ws_send(
                    websocket,
                    "error",
                    {
                        "code": "bad_payload",
                        "message": f"Invalid frame: {exc}",
                        "retriable": False,
                    },
                )
                continue

            msg_type = payload.get("type")

            if msg_type == "pong":
                continue

            if msg_type == "stop":
                if turn_task is not None and not turn_task.done():
                    turn_task.cancel()
                continue

            if msg_type == "dismiss":
                # Cancel any in-flight turn first.
                if turn_task is not None and not turn_task.done():
                    turn_task.cancel()
                # Verify a pending interrupt exists; if not, it's a no-op.
                snap = await agent_graph.aget_state({"configurable": {"thread_id": session_id, "checkpoint_ns": ""}})
                if _extract_pending_interrupt(snap) is None:
                    await _ws_send(websocket, "done", {})
                    continue
                turn_task = asyncio.create_task(
                    _ws_run_dismiss(
                        websocket,
                        session_id=session_id,
                        user_id=user.id,
                        conversation_service=conversation_service,
                        turn_registry=turn_registry,
                    )
                )
                continue

            if msg_type in ("message", "resume"):
                # Supersede any in-flight turn (race-safety; the frontend
                # should have awaited `done`/`error` before re-sending).
                if turn_task is not None and not turn_task.done():
                    turn_task.cancel()

                if msg_type == "message":
                    content = payload.get("content")
                    if not isinstance(content, str) or not content.strip():
                        await _ws_send(
                            websocket,
                            "error",
                            {
                                "code": "bad_payload",
                                "message": "`content` must be a non-empty string",
                                "retriable": False,
                            },
                        )
                        continue
                    pending_title: Optional[str] = None
                    if current_title is None:
                        pending_title = _derive_title(content)
                        await redis_store.update_session_title(session_id, pending_title)
                        current_title = pending_title
                    is_resume = False
                    turn_content = content
                    pending_session_title = pending_title
                else:
                    user_response = payload.get("user_response")
                    if not isinstance(user_response, str) or not user_response.strip():
                        await _ws_send(
                            websocket,
                            "error",
                            {
                                "code": "bad_payload",
                                "message": "`user_response` must be a non-empty string",
                                "retriable": False,
                            },
                        )
                        continue
                    snap = await agent_graph.aget_state(
                        {"configurable": {"thread_id": session_id, "checkpoint_ns": ""}}
                    )
                    if _extract_pending_interrupt(snap) is None:
                        await _ws_send(
                            websocket,
                            "error",
                            {
                                "code": "no_pending_interrupt",
                                "message": "No pending interrupt for this session",
                                "retriable": False,
                            },
                        )
                        continue
                    is_resume = True
                    turn_content = user_response
                    pending_session_title = None

                turn_task = asyncio.create_task(
                    _ws_run_turn(
                        websocket,
                        session_id=session_id,
                        user_id=user.id,
                        is_resume=is_resume,
                        content=turn_content,
                        conversation_service=conversation_service,
                        turn_registry=turn_registry,
                        pending_session_title=pending_session_title,
                    )
                )
                continue

            await _ws_send(
                websocket,
                "error",
                {
                    "code": "bad_payload",
                    "message": f"Unknown message type: {msg_type!r}",
                    "retriable": False,
                },
            )
    except WebSocketDisconnect:
        logging.info(
            "WS chat: disconnected",
            extra={"session_id": session_id, "user_id": str(user.id)},
        )
    except Exception:
        logging.exception(
            "WS chat: unexpected error",
            extra={"session_id": session_id, "user_id": str(user.id)},
        )
    finally:
        if heartbeat_task is not None and not heartbeat_task.done():
            heartbeat_task.cancel()
        if turn_task is not None and not turn_task.done():
            turn_task.cancel()
        try:
            await websocket.close()
        except Exception:
            pass
