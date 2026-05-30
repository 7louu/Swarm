import logging
import re
import time
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.types import Command

from swarm.agents.errors import AgentExecutionError, AgentTimeoutError
from swarm.agents.state import AgentState
from swarm.agents.tool_registry import ToolRegistry
from swarm.api.services.feature_flags import FeatureFlagService
from swarm.database.models.message_log import MessageLog
from swarm.database.models.user import UserRole
from swarm.integrations.chatwoot.client import ChatwootClient
from swarm.integrations.llm.base import BaseLLMService
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.qdrant.client import QdrantService
from swarm.memory import RedisStore
from swarm.prompts.context_builder import ContextBuilder

_TOOL_RESPONSE_REPR_RE = re.compile(r"^\s*ToolResponse\(.*\)\s*$", re.DOTALL)
_TRAILING_JSON_RE = re.compile(
    r"\s*\{\s*\"(?:tool|summary|success|arguments|data|name)\"\s*:.*$",
    re.DOTALL,
)
# Matches a content string that is *entirely* a JSON object (possibly
# wrapped in whitespace) — used to detect tool-call arg blobs that some
# models emit in the content field alongside the function call.
_PURE_JSON_RE = re.compile(r"^\s*\{.*\}\s*$", re.DOTALL)


def _sanitize_wire_content(content: str, strip_leading_json: bool = False) -> str:
    if not isinstance(content, str):
        return content
    stripped = content.strip()
    if not stripped:
        return content
    # Pure ToolResponse(...) repr leak: drop entirely (caller will fall back).
    if _TOOL_RESPONSE_REPR_RE.match(stripped):
        return ""
    # When the caller knows this is a message that also has tool_calls, apply
    # aggressive sanitization: if the entire content is a JSON object it is
    # almost certainly a tool-call arg blob, not user-facing prose.
    if strip_leading_json and _PURE_JSON_RE.match(stripped):
        return ""
    cleaned = _TRAILING_JSON_RE.sub("", content)
    return cleaned


def _trail_to_wire(trail: list[dict]) -> list[dict]:
    out: list[dict] = []
    for entry in trail or []:
        if not isinstance(entry, dict):
            continue
        out.append(
            {
                "hop": entry.get("hop"),
                "from": entry.get("from_agent"),
                "to": entry.get("to_agent"),
                "reason": entry.get("reason", ""),
                "ts": entry.get("ts"),
            }
        )
    return out


def _extract_pending_interrupt(snap: Any) -> Optional[dict]:
    next_nodes = getattr(snap, "next", None)
    if not next_nodes:
        return None
    tasks = getattr(snap, "tasks", None) or ()
    for task in tasks:
        interrupts = getattr(task, "interrupts", None) or ()
        for it in interrupts:
            value = getattr(it, "value", None)
            if isinstance(value, dict):
                return value
    return None


class ConversationService:
    def __init__(
        self,
        redis_store: "RedisStore",
        agent_graph,
        context_builder: "ContextBuilder",
        supervisor_llm,
        tool_registry: "ToolRegistry",
        llm_service: Optional[BaseLLMService] = None,
        llm_config: Optional[LLMIntegrationConfig] = None,
        qdrant_service: Optional[QdrantService] = None,
        chatwoot_client: Optional[ChatwootClient] = None,
        feature_flag_service: Optional[FeatureFlagService] = None,
    ):
        self.redis_store = redis_store
        self.agent_graph = agent_graph
        self.context_builder = context_builder
        self.supervisor_llm = supervisor_llm
        self.tool_registry = tool_registry
        self.llm_service = llm_service
        self.llm_config = llm_config
        self.qdrant_service = qdrant_service
        self.chatwoot_client = chatwoot_client
        self.feature_flag_service = feature_flag_service
        self._chatwoot_system_user_id: Optional[UUID] = None

    def _run_observability(self, session_id: str, user_id: Optional[UUID], *, surface: str) -> dict[str, Any]:
        backend = self.llm_config.local_llm_backend if self.llm_config is not None else "unknown"
        tags = [f"backend:{backend}", f"surface:{surface}", f"session:{session_id[:8]}"]
        metadata = {
            "session_id": session_id,
            "user_id": str(user_id) if user_id is not None else None,
            "thread_id": session_id,
            "swarm.surface": surface,
        }
        return {"run_name": "swarm.chat.turn", "tags": tags, "metadata": metadata}

    async def _process_message(self, session_id: str, message: str, user_id: Optional[UUID] = None) -> dict:
        start_time = time.time()

        logging.info(
            "ConversationService: started processing message",
            extra={"session_id": session_id, "message_length": len(message)},
        )

        # LangGraph will load prior `messages`, `current_agent`, etc. via thread_id.
        state: AgentState = {
            "messages": [HumanMessage(content=message)],
            "session_id": session_id,
        }

        config = {
            "configurable": {
                "thread_id": session_id,
                "checkpoint_ns": "",
                "context_builder": self.context_builder,
                "supervisor_llm": self.supervisor_llm,
                "tool_registry": self.tool_registry,
                "qdrant_service": self.qdrant_service,
                "redis_store": self.redis_store,
                "llm_service": self.llm_service,
                "llm_config": self.llm_config,
                "user_id": user_id,
                "feature_flag_service": self.feature_flag_service,
            },
            **self._run_observability(session_id, user_id, surface="rest"),
        }

        try:
            result = await self.agent_graph.ainvoke(state, config=config)
        except AgentExecutionError as exc:
            elapsed = time.time() - start_time
            logging.error(
                "ConversationService: agent execution failed: %s: %s",
                exc.code,
                exc,
                extra={"session_id": session_id, "duration_seconds": elapsed},
            )
            raise
        except TimeoutError as exc:
            raise AgentTimeoutError(str(exc) or "Agent timed out") from exc
        except KeyError as exc:
            raise AgentExecutionError(f"Missing configuration: {exc}", code="agent_misconfigured") from exc
        except Exception as exc:
            elapsed = time.time() - start_time
            logging.exception(
                "ConversationService: unexpected agent error",
                extra={"session_id": session_id, "duration_seconds": elapsed},
            )
            raise AgentExecutionError(str(exc) or "Agent execution failed") from exc

        final_messages: list[BaseMessage] = result.get("messages", [])
        final_agent = result.get("current_agent", "supervisor")

        content = ""
        disabled_agent: Optional[str] = None
        if final_messages:
            last_msg = final_messages[-1]
            if isinstance(last_msg, AIMessage):
                content = last_msg.content
                extras = getattr(last_msg, "additional_kwargs", None) or {}
                disabled_agent = extras.get("disabled_agent")

        transfer_occurred = len(result.get("agent_trail") or []) > 1

        elapsed = time.time() - start_time
        latency_ms = int(elapsed * 1000)
        logging.info(
            "ConversationService: message processed successfully",
            extra={
                "session_id": session_id,
                "duration_seconds": elapsed,
                "final_agent": final_agent,
                "transfer_occurred": transfer_occurred,
            },
        )

        await self._write_message_logs(
            session_id=session_id,
            user_id=user_id,
            agent=final_agent,
            user_message_length=len(message),
            assistant_message_length=len(content) if isinstance(content, str) else 0,
            latency_ms=latency_ms,
        )

        return {
            "agent_name": final_agent,
            "content": content,
            "session_id": session_id,
            "transfer_occurred": transfer_occurred,
            "disabled_agent": disabled_agent,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _stream_supervisor_mode(
        self,
        *,
        session_id: str,
        stream_input: Any,
        config: dict,
        user_id: Optional[UUID],
        user_message_length: int,
        start_time: float,
    ):
        accumulated_trail: list[dict] = []
        accumulated_tool_calls: list[dict] = []
        last_content: str = ""
        last_agent: str = "supervisor"
        last_disabled_agent: Optional[str] = None
        last_specialist_agent: Optional[str] = None
        last_supervisor_reason: str = ""
        # Per-agent rolling buffer of streamed tokens. Each chunk is appended
        # to the buffer, the full buffer is sanitized (to detect and lop off
        # trailing JSON-blob leaks), and only the delta vs what was already
        # emitted is yielded as a `token` event. This keeps the live UI clean
        # even when the LLM mid-stream starts spilling a JSON tool call as text.
        token_buffer: dict[str, str] = {}
        emitted_safe: dict[str, str] = {}
        # Tracks which specialist nodes have emitted at least one streaming
        # token chunk on this turn. Used to (a) emit `agent_started` on the
        # first token instead of waiting for the node to finish, and (b)
        # avoid a double `agent_started` from the `updates` arm fallback.
        token_seen: set[str] = set()

        try:
            # Mixed stream mode:
            #   - "messages" yields (AIMessageChunk, metadata) per LLM token
            #   - "updates"  yields {node_name: update_dict} per super-step
            # When a list of modes is passed, each item is a (mode, payload)
            # tuple instead of a bare payload.
            async for mode, chunk in self.agent_graph.astream(
                stream_input, config=config, stream_mode=["updates", "messages", "custom"]
            ):
                if mode == "custom":
                    event_name = chunk.get("name") if isinstance(chunk, dict) else None
                    event_data = chunk.get("data", {}) if isinstance(chunk, dict) else {}
                    if event_name == "tool_start":
                        yield {"event": "tool_start", "data": event_data}
                    elif event_name == "tool_end":
                        yield {"event": "tool_end", "data": event_data}
                        accumulated_tool_calls.append(event_data)
                    continue

                if mode == "messages":
                    # `chunk` is (AIMessageChunk, metadata). The supervisor's
                    # streaming JSON output is internal; only specialist
                    # tokens are surfaced to the UI.
                    msg_chunk, meta = chunk
                    node_name = (meta or {}).get("langgraph_node")
                    if node_name in (None, "supervisor"):
                        continue
                    # Chunks with tool_call_chunks carry streaming tool-call
                    # argument JSON — never surface these as visible tokens.
                    if getattr(msg_chunk, "tool_call_chunks", None):
                        continue
                    content = getattr(msg_chunk, "content", "")
                    if not isinstance(content, str) or not content:
                        continue
                    if node_name not in token_seen:
                        token_seen.add(node_name)
                        yield {
                            "event": "agent_started",
                            "data": {"agent": node_name},
                        }
                    # Append to running buffer, sanitize the whole buffer
                    # (so trailing JSON leaks are stripped even mid-stream),
                    # and emit only the delta vs what we already sent.
                    buf = token_buffer.get(node_name, "") + content
                    token_buffer[node_name] = buf
                    safe = _sanitize_wire_content(buf)
                    prev = emitted_safe.get(node_name, "")
                    if safe.startswith(prev) and len(safe) > len(prev):
                        delta = safe[len(prev) :]
                        emitted_safe[node_name] = safe
                        yield {
                            "event": "token",
                            "data": {"agent": node_name, "chunk": delta},
                        }
                    # If `safe` shrank vs `prev` (the buffer crossed into a
                    # JSON blob that got stripped), we just stop emitting —
                    # the prior tokens are already rendered and the final
                    # canonical `last_content` will reconcile on commit.
                    continue

                # mode == "updates": chunk is {node_name: update_dict}
                for node_name, node_update in chunk.items():
                    if not isinstance(node_update, dict):
                        # LangGraph may yield non-dict markers for some
                        # internal events; skip defensively.
                        continue

                    if node_name == "supervisor":
                        trail_delta = node_update.get("agent_trail") or []
                        accumulated_trail.extend(trail_delta)
                        hop = node_update.get("hop_count", 0)
                        next_agent = node_update.get("next_agent")
                        handoff_ctx = node_update.get("handoff_context") or {}
                        reason = handoff_ctx.get("reason", "") or ""
                        last_supervisor_reason = reason
                        # Map FINISH -> "END" in the wire event for the UI;
                        # internal naming stays in handoff_context.
                        to_agent_label = "END" if (next_agent in (None, "FINISH")) else str(next_agent)
                        yield {
                            "event": "supervisor_decision",
                            "data": {
                                "hop": hop,
                                "from_agent": handoff_ctx.get("from_agent"),
                                "to_agent": to_agent_label,
                                "reason": reason,
                            },
                        }
                        # Apology messages live on the supervisor update for
                        # disabled / hop_cap / unknown / supervisor_timeout.
                        # Persistence is handled by the checkpointer (the
                        # supervisor node already wrote them to state); we
                        # only inspect them here for wire output.
                        for msg in node_update.get("messages") or []:
                            if isinstance(msg, AIMessage) and isinstance(msg.content, str):
                                if msg.content.strip():
                                    last_content = msg.content
                                    last_agent = "supervisor"
                        disabled = node_update.get("disabled_agent")
                        if disabled:
                            last_disabled_agent = disabled
                        continue

                    # Specialist node update. The Command's `update` dict
                    # surfaces as `node_update` in stream_mode="updates".
                    # `agent_started` is normally emitted on the first
                    # streaming token (above). Emit here only as fallback
                    # for nodes that produced output without streaming.
                    if node_name not in token_seen:
                        token_seen.add(node_name)
                        yield {
                            "event": "agent_started",
                            "data": {"agent": node_name},
                        }
                    for msg in node_update.get("messages") or []:
                        if isinstance(msg, AIMessage) and isinstance(msg.content, str) and msg.content.strip():
                            # If this message also carries tool_calls it is an
                            # internal routing signal. Apply aggressive JSON
                            # stripping so args blobs never reach the UI.
                            has_tool_calls = bool(getattr(msg, "tool_calls", None))
                            sanitized = _sanitize_wire_content(
                                msg.content,
                                strip_leading_json=has_tool_calls,
                            )
                            if not sanitized.strip():
                                # Pure tool/handoff payload leaked through —
                                # do not render an empty bubble for it.
                                continue
                            last_content = sanitized
                            last_agent = node_name
                            last_specialist_agent = node_name
                            extras = getattr(msg, "additional_kwargs", None) or {}
                            disabled = extras.get("disabled_agent")
                            if disabled:
                                last_disabled_agent = disabled
                            yield {
                                "event": "agent_message",
                                "data": {
                                    "agent": node_name,
                                    "content": sanitized,
                                    "disabled_agent": last_disabled_agent,
                                },
                            }
        except AgentExecutionError as exc:
            yield {
                "event": "error",
                "data": {"code": exc.code, "message": str(exc), "retriable": exc.retriable},
            }
            return
        except TimeoutError as exc:
            detail = str(exc) or "Agent timed out"
            yield {
                "event": "error",
                "data": {"code": "timeout", "message": detail, "retriable": True},
            }
            return
        except KeyError as exc:
            detail = f"Missing configuration: {exc}"
            yield {
                "event": "error",
                "data": {
                    "code": "agent_misconfigured",
                    "message": detail,
                    "retriable": False,
                },
            }
            return
        except Exception as exc:
            detail = f"{type(exc).__name__}: {exc}"
            logging.exception(
                "ConversationService: stream_web_message (supervisor) unexpected error",
                extra={"session_id": session_id},
            )
            yield {
                "event": "error",
                "data": {
                    "code": "agent_failed",
                    "message": str(exc) or "Agent execution failed",
                    "retriable": True,
                },
            }
            return

        # Pending HITL interrupt detection. If the supervisor called
        # `lg_interrupt(...)`, the graph paused mid-node and `snap.next`
        # will be non-empty. Surface the interrupt question as a wire
        # event and return early — no `final` / `done` for this turn.
        try:
            snap = await self.agent_graph.aget_state(config)
        except Exception as exc:
            logging.warning(
                "ConversationService: aget_state failed after astream: %s",
                exc,
                extra={"session_id": session_id},
            )
            snap = None

        pending = _extract_pending_interrupt(snap) if snap is not None else None
        if pending is not None:
            yield {
                "event": "interrupt",
                "data": {
                    "session_id": session_id,
                    "question": pending.get("question", ""),
                    "hop": pending.get("hop"),
                },
            }
            return

        # Stable current_agent: prefer the last specialist that actually
        # replied; fall back to "supervisor" for pure-apology turns. The
        # graph itself wrote `current_agent` to the checkpoint; this value
        # is only used for the wire payload + the fallback persistence below.
        final_agent = last_specialist_agent or "supervisor"

        # Empty-content fallback so the UI never renders an empty
        # assistant bubble. Persist via aupdate_state so the fallback
        # survives reload (the graph never produced this message).
        if not last_content.strip():
            fallback = "I wasn't able to produce a response for that. Could you rephrase or add a bit more detail?"
            fallback_msg = AIMessage(content=fallback)
            try:
                await self.agent_graph.aupdate_state(
                    config,
                    {"messages": [fallback_msg], "current_agent": final_agent},
                )
            except Exception as exc:
                logging.warning(
                    "ConversationService: failed to persist fallback message: %s",
                    exc,
                    extra={"session_id": session_id},
                )
            last_content = fallback
            last_agent = final_agent

        wire_trail = _trail_to_wire(accumulated_trail)

        # Persist trail + tool_calls on the last AIMessage in the checkpoint
        # so they survive page reload and are returned by the history endpoint.
        if snap is not None:
            snap_values = getattr(snap, "values", None) or {}
            snap_messages = snap_values.get("messages") or []
            for raw_msg in reversed(snap_messages):
                if isinstance(raw_msg, AIMessage):
                    try:
                        old_kwargs = dict(getattr(raw_msg, "additional_kwargs", None) or {})
                        old_kwargs["trail"] = wire_trail
                        old_kwargs["tool_calls_made"] = accumulated_tool_calls
                        updated = AIMessage(
                            content=raw_msg.content,
                            id=raw_msg.id,
                            name=getattr(raw_msg, "name", None),
                            tool_calls=list(getattr(raw_msg, "tool_calls", None) or []),
                            additional_kwargs=old_kwargs,
                        )
                        await self.agent_graph.aupdate_state(config, {"messages": [updated]})
                    except Exception as exc:
                        logging.warning(
                            "ConversationService: failed to persist trail/tool_calls to checkpoint: %s",
                            exc,
                            extra={"session_id": session_id},
                        )
                    break

        yield {
            "event": "final",
            "data": {
                "agent": last_agent,
                "content": last_content,
                "trail": wire_trail,
                "disabled_agent": last_disabled_agent,
                "reason": last_supervisor_reason,
                "tool_calls": accumulated_tool_calls,
            },
        }

        elapsed = time.time() - start_time
        latency_ms = int(elapsed * 1000)
        await self._write_message_logs(
            session_id=session_id,
            user_id=user_id,
            agent=final_agent,
            user_message_length=user_message_length,
            assistant_message_length=len(last_content),
            latency_ms=latency_ms,
        )

        yield {
            "event": "done",
            "data": {
                "final_agent": final_agent,
                "transfer_occurred": len(accumulated_trail) > 1,
                "disabled_agent": last_disabled_agent,
            },
        }

    async def _write_message_logs(
        self,
        *,
        session_id: str,
        user_id: Optional[UUID],
        agent: str,
        user_message_length: int,
        assistant_message_length: int,
        latency_ms: int,
    ) -> None:
        try:
            async with self.tool_registry.session_factory() as db_session:
                db_session.add(
                    MessageLog(
                        session_id=session_id,
                        user_id=user_id,
                        agent=agent,
                        role="user",
                        content_length=user_message_length,
                        latency_ms=None,
                    )
                )
                db_session.add(
                    MessageLog(
                        session_id=session_id,
                        user_id=user_id,
                        agent=agent,
                        role="assistant",
                        content_length=assistant_message_length,
                        latency_ms=latency_ms,
                    )
                )
                await db_session.commit()
        except Exception as exc:
            logging.warning(
                "ConversationService: message_log write failed: %s",
                exc,
                extra={"session_id": session_id},
            )

    async def stream_web_message(
        self,
        session_id: str,
        message: str,
        user_id: Optional[UUID] = None,
    ):

        start_time = time.time()

        yield {
            "event": "ack",
            "data": {
                "session_id": session_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }

        # The checkpointer is the canonical store for prior turns; we feed
        # only the new user turn here. LangGraph hydrates `messages`,
        # `current_agent`, etc. via thread_id.
        state: AgentState = {
            "messages": [HumanMessage(content=message)],
            "session_id": session_id,
        }
        config = {
            "configurable": {
                "thread_id": session_id,
                "checkpoint_ns": "",
                "context_builder": self.context_builder,
                "supervisor_llm": self.supervisor_llm,
                "tool_registry": self.tool_registry,
                "qdrant_service": self.qdrant_service,
                "redis_store": self.redis_store,
                "llm_service": self.llm_service,
                "llm_config": self.llm_config,
                "user_id": user_id,
                "feature_flag_service": self.feature_flag_service,
            },
            **self._run_observability(session_id, user_id, surface="ws"),
        }

        async for evt in self._stream_supervisor_mode(
            session_id=session_id,
            stream_input=state,
            config=config,
            user_id=user_id,
            user_message_length=len(message),
            start_time=start_time,
        ):
            yield evt

    async def resume_web_message(
        self,
        session_id: str,
        user_response: str,
        user_id: Optional[UUID] = None,
    ):
        start_time = time.time()

        yield {
            "event": "ack",
            "data": {
                "session_id": session_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }

        config = {
            "configurable": {
                "thread_id": session_id,
                "checkpoint_ns": "",
                "context_builder": self.context_builder,
                "supervisor_llm": self.supervisor_llm,
                "tool_registry": self.tool_registry,
                "qdrant_service": self.qdrant_service,
                "redis_store": self.redis_store,
                "llm_service": self.llm_service,
                "llm_config": self.llm_config,
                "user_id": user_id,
                "feature_flag_service": self.feature_flag_service,
            },
            **self._run_observability(session_id, user_id, surface="ws_resume"),
        }

        # Append the user's clarification to the checkpoint state so it is
        # visible in history (and so the supervisor's LLM sees it on the
        # node re-run that follows the resume).
        try:
            await self.agent_graph.aupdate_state(config, {"messages": [HumanMessage(content=user_response)]})
        except Exception as exc:
            logging.exception(
                "ConversationService: aupdate_state failed before resume",
                extra={"session_id": session_id},
            )
            yield {
                "event": "error",
                "data": {
                    "code": "resume_failed",
                    "message": f"Could not update conversation state: {exc}",
                    "retriable": True,
                },
            }
            return

        async for evt in self._stream_supervisor_mode(
            session_id=session_id,
            stream_input=Command(resume=user_response),
            config=config,
            user_id=user_id,
            user_message_length=len(user_response),
            start_time=start_time,
        ):
            yield evt

    async def cancel_interrupt(
        self,
        session_id: str,
        user_id: Optional[UUID] = None,
    ):
        from swarm.agents.supervisor import DISMISS_SENTINEL

        start_time = time.time()

        yield {
            "event": "ack",
            "data": {
                "session_id": session_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }

        config = {
            "configurable": {
                "thread_id": session_id,
                "checkpoint_ns": "",
                "context_builder": self.context_builder,
                "supervisor_llm": self.supervisor_llm,
                "tool_registry": self.tool_registry,
                "qdrant_service": self.qdrant_service,
                "redis_store": self.redis_store,
                "llm_service": self.llm_service,
                "llm_config": self.llm_config,
                "user_id": user_id,
                "feature_flag_service": self.feature_flag_service,
            },
            **self._run_observability(session_id, user_id, surface="ws_dismiss"),
        }

        try:
            # Drain the graph silently with the dismiss sentinel; the
            # supervisor is wired to short-circuit to FINISH on this value.
            async for _ in self.agent_graph.astream(
                Command(resume=DISMISS_SENTINEL),
                config=config,
                stream_mode="updates",
            ):
                pass
        except Exception as exc:
            logging.exception(
                "ConversationService: cancel_interrupt failed",
                extra={"session_id": session_id},
            )
            yield {
                "event": "error",
                "data": {
                    "code": "dismiss_failed",
                    "message": str(exc) or "Could not cancel interrupt",
                    "retriable": True,
                },
            }
            return

        elapsed = time.time() - start_time
        logging.info(
            "ConversationService: HITL dismissed",
            extra={"session_id": session_id, "elapsed_seconds": round(elapsed, 3)},
        )
        yield {"event": "done", "data": {}}

    async def _resolve_chatwoot_system_user(self) -> Optional[UUID]:
        if self._chatwoot_system_user_id is not None:
            return self._chatwoot_system_user_id

        try:
            from sqlalchemy import select

            from swarm.database.models.user import User
            from swarm.database.session import get_session

            async for session in get_session():
                stmt = select(User).where(User.role == UserRole.PLATFORM_ADMIN).order_by(User.created_at).limit(1)
                result = await session.execute(stmt)
                user = result.scalars().first()
                if user is not None:
                    self._chatwoot_system_user_id = user.id
                    return user.id
        except Exception as e:
            logging.error(
                "ConversationService: failed to resolve chatwoot system user: %s",
                str(e),
            )
        return None

    async def handle_incoming_message(self, conversation_id: int, message: str) -> None:
        if self.chatwoot_client is None:
            raise RuntimeError("handle_incoming_message requires a chatwoot_client")

        session_id = f"chatwoot:{conversation_id}"
        system_user_id = await self._resolve_chatwoot_system_user()

        try:
            await self.chatwoot_client.toggle_typing(conversation_id, typing_status="on")

            result = await self._process_message(session_id, message, user_id=system_user_id)

            if result["content"]:
                await self.chatwoot_client.send_message(conversation_id, result["content"])

        except AgentExecutionError as e:
            if e.code == "agent_misconfigured":
                logging.error(
                    "ConversationService: config error: %s",
                    str(e),
                    extra={"session_id": session_id},
                )
                fallback_text = "[Configuration error. Please contact support.]"
            else:
                logging.error(
                    "ConversationService: graph execution error: %s: %s",
                    e.code,
                    str(e),
                    extra={"session_id": session_id},
                )
                fallback_text = "[An error occurred. Please try again.]"
            try:
                await self.chatwoot_client.send_message(conversation_id, fallback_text)
            except Exception as send_err:
                logging.error(
                    "ConversationService: failed to send error message: %s",
                    type(send_err).__name__,
                    extra={"session_id": session_id},
                )
        except KeyError as e:
            logging.error(
                "ConversationService: config key error: %s",
                str(e),
                extra={"session_id": session_id},
            )
            try:
                await self.chatwoot_client.send_message(
                    conversation_id, "[Configuration error. Please contact support.]"
                )
            except Exception as send_err:
                logging.error(
                    "ConversationService: failed to send error message: %s",
                    type(send_err).__name__,
                    extra={"session_id": session_id},
                )
        except Exception as e:
            logging.exception(
                "ConversationService: graph execution error: %s: %s",
                type(e).__name__,
                str(e),
                extra={"session_id": session_id},
            )
            try:
                await self.chatwoot_client.send_message(conversation_id, "[An error occurred. Please try again.]")
            except Exception as send_err:
                logging.error(
                    "ConversationService: failed to send error message: %s",
                    type(send_err).__name__,
                    extra={"session_id": session_id},
                )
        finally:
            try:
                await self.chatwoot_client.toggle_typing(conversation_id, typing_status="off")
            except Exception as e:
                logging.error(
                    "ConversationService: failed to toggle typing off: %s",
                    type(e).__name__,
                    extra={"session_id": session_id},
                )
