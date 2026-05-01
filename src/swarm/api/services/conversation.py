import logging
import time
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage

from swarm.agents.errors import AgentExecutionError, AgentTimeoutError
from swarm.agents.state import AgentState
from swarm.agents.tool_registry import ToolRegistry
from swarm.api.services.feature_flags import FeatureFlagService
from swarm.database.models.user import UserRole
from swarm.integrations.chatwoot.client import ChatwootClient
from swarm.integrations.llm.base import BaseLLMService
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.qdrant.client import QdrantService
from swarm.memory import RedisStore
from swarm.prompts.context_builder import ContextBuilder


class ConversationService:
    def __init__(
        self,
        redis_store: "RedisStore",
        agent_graph,
        context_builder: "ContextBuilder",
        router_llm,
        tool_registry: "ToolRegistry",
        llm_service: Optional[BaseLLMService] = None,
        llm_config: Optional[LLMIntegrationConfig] = None,
        qdrant_service: Optional["QdrantService"] = None,
        chatwoot_client: Optional[ChatwootClient] = None,
        feature_flag_service: Optional["FeatureFlagService"] = None,
        graph_mode: str = "router",
    ):
        self.redis_store = redis_store
        self.agent_graph = agent_graph
        self.context_builder = context_builder
        self.router_llm = router_llm
        self.tool_registry = tool_registry
        self.llm_service = llm_service
        self.llm_config = llm_config
        self.qdrant_service = qdrant_service
        self.chatwoot_client = chatwoot_client
        self.feature_flag_service = feature_flag_service
        self.graph_mode = graph_mode
        self._chatwoot_system_user_id: Optional[UUID] = None

    @staticmethod
    def _dict_to_base_message(msg_dict: dict) -> BaseMessage:
        msg_type = msg_dict.get("type", "").lower()
        content = msg_dict.get("content", "")
        name = msg_dict.get("name")
        additional_kwargs = msg_dict.get("additional_kwargs", {})

        if msg_type == "human":
            return HumanMessage(content=content, name=name, additional_kwargs=additional_kwargs)
        elif msg_type == "ai":
            tool_calls = msg_dict.get("tool_calls", [])
            return AIMessage(
                content=content,
                name=name,
                tool_calls=tool_calls,
                additional_kwargs=additional_kwargs,
            )
        elif msg_type == "system":
            return SystemMessage(content=content, name=name, additional_kwargs=additional_kwargs)
        elif msg_type == "tool":
            tool_call_id = msg_dict.get("tool_call_id", "")
            return ToolMessage(content=content, tool_call_id=tool_call_id, name=name)
        else:
            return HumanMessage(content=content, name=name, additional_kwargs=additional_kwargs)

    @staticmethod
    def _base_message_to_dict(msg: BaseMessage) -> dict:
        msg_type_map = {
            "human": "human",
            "ai": "ai",
            "system": "system",
            "tool": "tool",
        }
        msg_type = msg_type_map.get(msg.type, msg.type)

        result = {
            "type": msg_type,
            "content": msg.content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if hasattr(msg, "tool_calls") and msg.tool_calls:
            result["tool_calls"] = msg.tool_calls

        if hasattr(msg, "name") and msg.name:
            result["name"] = msg.name

        if hasattr(msg, "additional_kwargs") and msg.additional_kwargs:
            result["additional_kwargs"] = msg.additional_kwargs

        if hasattr(msg, "tool_call_id") and getattr(msg, "tool_call_id", None):
            result["tool_call_id"] = msg.tool_call_id

        return result

    async def _process_message(self, session_id: str, message: str, user_id: Optional[UUID] = None) -> dict:
        start_time = time.time()

        logging.info(
            "ConversationService: started processing message",
            extra={"session_id": session_id, "message_length": len(message)},
        )
        messages_dicts = await self.redis_store.get_messages(session_id)
        history_count = len(messages_dicts)
        messages: list[BaseMessage] = [self._dict_to_base_message(msg_dict) for msg_dict in messages_dicts]
        user_message = HumanMessage(content=message)
        messages.append(user_message)

        # Persist the user message FIRST. Previously this happened after the
        # graph ran, which meant a graph crash silently lost the user's turn
        # from the conversation history.
        await self.redis_store.add_message(session_id, self._base_message_to_dict(user_message))

        current_agent = await self.redis_store.get_current_agent(session_id)

        state: AgentState = {
            "messages": messages,
            "current_agent": current_agent or "router",
            "classification": "",
            "session_id": session_id,
            "transfer_requested": False,
            "classification_confidence": 0.0,
            "transfer_count": 0,
            "disabled_agent": None,
            "next_agent": None,
            "handoff_context": None,
            "agent_trail": [],
            "hop_count": 0,
        }

        config = {
            "configurable": {
                "context_builder": self.context_builder,
                "router_llm": self.router_llm,
                "tool_registry": self.tool_registry,
                "qdrant_service": self.qdrant_service,
                "redis_store": self.redis_store,
                "llm_service": self.llm_service,
                "llm_config": self.llm_config,
                "user_id": user_id,
                "feature_flag_service": self.feature_flag_service,
                "graph_mode": self.graph_mode,
            }
        }

        try:
            result = await self.agent_graph.ainvoke(state, config=config)
        except AgentExecutionError as exc:
            await self._persist_system_error(session_id, exc.code, str(exc))
            elapsed = time.time() - start_time
            logging.error(
                "ConversationService: agent execution failed: %s: %s",
                exc.code,
                exc,
                extra={"session_id": session_id, "duration_seconds": elapsed},
            )
            raise
        except TimeoutError as exc:
            await self._persist_system_error(session_id, "timeout", str(exc) or "Agent timed out")
            raise AgentTimeoutError(str(exc) or "Agent timed out") from exc
        except KeyError as exc:
            # Missing configurable -> wiring bug, surface as agent_misconfigured.
            await self._persist_system_error(
                session_id,
                "agent_misconfigured",
                f"Missing configuration: {exc}",
            )
            raise AgentExecutionError(f"Missing configuration: {exc}", code="agent_misconfigured") from exc
        except Exception as exc:
            await self._persist_system_error(
                session_id,
                "agent_failed",
                f"{type(exc).__name__}: {exc}",
            )
            elapsed = time.time() - start_time
            logging.exception(
                "ConversationService: unexpected agent error",
                extra={"session_id": session_id, "duration_seconds": elapsed},
            )
            raise AgentExecutionError(str(exc) or "Agent execution failed") from exc

        final_messages: list[BaseMessage] = result.get("messages", [])
        # `history_count + 1` accounts for the user message we already
        # persisted above; only persist messages produced by the graph.
        new_messages = final_messages[history_count + 1 :]
        for msg in new_messages:
            msg_dict = self._base_message_to_dict(msg)
            await self.redis_store.add_message(session_id, msg_dict)

        final_agent = result.get("current_agent", "router")
        await self.redis_store.set_current_agent(session_id, final_agent)

        content = ""
        disabled_agent: Optional[str] = None
        if final_messages:
            last_msg = final_messages[-1]
            if isinstance(last_msg, AIMessage):
                content = last_msg.content
                extras = getattr(last_msg, "additional_kwargs", None) or {}
                disabled_agent = extras.get("disabled_agent")

        transfer_count = result.get("transfer_count", 0)

        elapsed = time.time() - start_time
        latency_ms = int(elapsed * 1000)
        logging.info(
            "ConversationService: message processed successfully",
            extra={
                "session_id": session_id,
                "duration_seconds": elapsed,
                "final_agent": final_agent,
                "transfer_occurred": transfer_count > 0,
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
            "classification": result.get("classification", ""),
            "session_id": session_id,
            "transfer_occurred": transfer_count > 0,
            "disabled_agent": disabled_agent,
        }

    async def _stream_supervisor_mode(
        self,
        *,
        session_id: str,
        state: AgentState,
        config: dict,
        user_id: Optional[UUID],
        user_message_length: int,
        start_time: float,
    ):
        accumulated_trail: list[dict] = []
        last_content: str = ""
        last_agent: str = "supervisor"
        last_disabled_agent: Optional[str] = None
        last_specialist_agent: Optional[str] = None
        last_supervisor_reason: str = ""

        try:
            async for chunk in self.agent_graph.astream(state, config=config, stream_mode="updates"):
                # `chunk` is `{node_name: update_dict}` per super-step.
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
                        # internal sentinel naming stays in handoff_context.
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
                        for msg in node_update.get("messages") or []:
                            await self.redis_store.add_message(session_id, self._base_message_to_dict(msg))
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
                    yield {
                        "event": "agent_started",
                        "data": {"agent": node_name},
                    }
                    for msg in node_update.get("messages") or []:
                        await self.redis_store.add_message(session_id, self._base_message_to_dict(msg))
                        if isinstance(msg, AIMessage) and isinstance(msg.content, str) and msg.content.strip():
                            last_content = msg.content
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
                                    "content": msg.content,
                                    "disabled_agent": last_disabled_agent,
                                },
                            }
        except AgentExecutionError as exc:
            await self._persist_system_error(session_id, exc.code, str(exc))
            yield {
                "event": "error",
                "data": {"code": exc.code, "message": str(exc), "retriable": exc.retriable},
            }
            return
        except TimeoutError as exc:
            detail = str(exc) or "Agent timed out"
            await self._persist_system_error(session_id, "timeout", detail)
            yield {
                "event": "error",
                "data": {"code": "timeout", "message": detail, "retriable": True},
            }
            return
        except KeyError as exc:
            detail = f"Missing configuration: {exc}"
            await self._persist_system_error(session_id, "agent_misconfigured", detail)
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
            await self._persist_system_error(session_id, "agent_failed", detail)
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

        # Stable current_agent for Redis: prefer the last specialist that
        # actually replied; fall back to "supervisor" for pure-apology turns.
        final_agent = last_specialist_agent or "supervisor"
        await self.redis_store.set_current_agent(session_id, final_agent)

        # Empty-content fallback. Matches router-mode behavior so the UI
        # never renders an empty assistant bubble.
        if not last_content.strip():
            fallback = "I wasn't able to produce a response for that. Could you rephrase or add a bit more detail?"
            fallback_msg = AIMessage(content=fallback)
            await self.redis_store.add_message(session_id, self._base_message_to_dict(fallback_msg))
            last_content = fallback
            last_agent = final_agent

        yield {
            "event": "final",
            "data": {
                "agent": last_agent,
                "content": last_content,
                "trail": accumulated_trail,
                "disabled_agent": last_disabled_agent,
                "reason": last_supervisor_reason,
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

    async def _persist_system_error(self, session_id: str, code: str, detail: str) -> None:
        """Persist a system error marker to Redis history.

        Failure here is logged but never re-raised — losing the marker is
        acceptable; what matters is that the original exception bubbles up.
        """
        try:
            await self.redis_store.add_message(
                session_id,
                {
                    "type": "system",
                    "content": f"[error] {detail}",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "additional_kwargs": {"error_code": code},
                },
            )
        except Exception as exc:
            logging.warning(
                "ConversationService: failed to persist system error marker: %s",
                exc,
                extra={"session_id": session_id},
            )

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
            from swarm.database.models.message_log import MessageLog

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

    async def handle_web_message(self, session_id: str, message: str, user_id: Optional[UUID] = None) -> dict:
        return await self._process_message(session_id, message, user_id=user_id)

    async def stream_web_message(
        self,
        session_id: str,
        message: str,
        user_id: Optional[UUID] = None,
    ):

        start_time = time.time()

        messages_dicts = await self.redis_store.get_messages(session_id)
        history_messages: list[BaseMessage] = [self._dict_to_base_message(m) for m in messages_dicts]
        user_message = HumanMessage(content=message)
        history_messages.append(user_message)

        await self.redis_store.add_message(session_id, self._base_message_to_dict(user_message))

        yield {
            "event": "ack",
            "data": {
                "session_id": session_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        }

        current_agent = await self.redis_store.get_current_agent(session_id)
        state: AgentState = {
            "messages": history_messages,
            "current_agent": current_agent or "router",
            "classification": "",
            "session_id": session_id,
            "transfer_requested": False,
            "classification_confidence": 0.0,
            "transfer_count": 0,
            "disabled_agent": None,
            "next_agent": None,
            "handoff_context": None,
            "agent_trail": [],
            "hop_count": 0,
        }
        config = {
            "configurable": {
                "context_builder": self.context_builder,
                "router_llm": self.router_llm,
                "tool_registry": self.tool_registry,
                "qdrant_service": self.qdrant_service,
                "redis_store": self.redis_store,
                "llm_service": self.llm_service,
                "llm_config": self.llm_config,
                "user_id": user_id,
                "feature_flag_service": self.feature_flag_service,
                "graph_mode": self.graph_mode,
            }
        }

        prev_msg_count = len(history_messages)
        final_state: dict | None = None
        final_agent: str = current_agent or "router"
        last_content: str = ""
        last_disabled_agent: Optional[str] = None
        emitted_router = False

        # Supervisor-mode streaming: brand-new event contract built around
        # per-node updates. Router-mode streaming below is left untouched
        # since router-mode is removed entirely in PR 5.
        if self.graph_mode == "supervisor":
            async for evt in self._stream_supervisor_mode(
                session_id=session_id,
                state=state,
                config=config,
                user_id=user_id,
                user_message_length=len(message),
                start_time=start_time,
            ):
                yield evt
            return

        try:
            async for chunk in self.agent_graph.astream(state, config=config):
                # LangGraph astream yields one entry per node: {node_name: full_state_after_node}
                for node_name, node_state in chunk.items():
                    final_state = node_state
                    if node_name == "router" and not emitted_router:
                        emitted_router = True
                        yield {
                            "event": "router",
                            "data": {
                                "classification": node_state.get("classification", ""),
                                "target_agent": node_state.get("current_agent", ""),
                                "confidence": node_state.get("classification_confidence", 0.0),
                            },
                        }
                        continue

                    # For non-router nodes, persist + emit any new AI messages.
                    node_messages: list[BaseMessage] = node_state.get("messages", [])
                    new_messages = node_messages[prev_msg_count:]
                    prev_msg_count = len(node_messages)
                    for msg in new_messages:
                        msg_dict = self._base_message_to_dict(msg)
                        await self.redis_store.add_message(session_id, msg_dict)
                        if isinstance(msg, AIMessage):
                            extras = getattr(msg, "additional_kwargs", None) or {}
                            disabled_agent = extras.get("disabled_agent")
                            content = msg.content if isinstance(msg.content, str) else ""
                            has_tool_calls = bool(getattr(msg, "tool_calls", None))
                            if not content.strip() and not has_tool_calls:
                                logging.warning(
                                    "Conversation: dropping empty AIMessage from %s",
                                    node_name,
                                    extra={"session_id": session_id},
                                )
                                continue
                            last_content = content
                            last_disabled_agent = disabled_agent
                            final_agent = node_name
                            yield {
                                "event": "agent_message",
                                "data": {
                                    "agent_name": node_name,
                                    "content": last_content,
                                    "disabled_agent": disabled_agent,
                                },
                            }
        except AgentExecutionError as exc:
            await self._persist_system_error(session_id, exc.code, str(exc))
            yield {
                "event": "error",
                "data": {"code": exc.code, "message": str(exc), "retriable": exc.retriable},
            }
            return
        except TimeoutError as exc:
            detail = str(exc) or "Agent timed out"
            await self._persist_system_error(session_id, "timeout", detail)
            yield {"event": "error", "data": {"code": "timeout", "message": detail, "retriable": True}}
            return
        except KeyError as exc:
            detail = f"Missing configuration: {exc}"
            await self._persist_system_error(session_id, "agent_misconfigured", detail)
            yield {
                "event": "error",
                "data": {"code": "agent_misconfigured", "message": detail, "retriable": False},
            }
            return
        except Exception as exc:
            detail = f"{type(exc).__name__}: {exc}"
            await self._persist_system_error(session_id, "agent_failed", detail)
            logging.exception(
                "ConversationService: stream_web_message unexpected error",
                extra={"session_id": session_id},
            )
            yield {
                "event": "error",
                "data": {"code": "agent_failed", "message": str(exc) or "Agent execution failed", "retriable": True},
            }
            return

        if final_state is not None:
            final_agent = final_state.get("current_agent", final_agent)
            await self.redis_store.set_current_agent(session_id, final_agent)
            transfer_count = final_state.get("transfer_count", 0)
        else:
            transfer_count = 0

        # If the graph finished without producing any visible content (e.g.
        # the local model emitted only chain-of-thought that got stripped),
        # surface a fallback so the UI never renders an empty turn.
        if not last_content.strip():
            fallback = "I wasn't able to produce a response for that. Could you rephrase or add a bit more detail?"
            fallback_msg = AIMessage(content=fallback)
            await self.redis_store.add_message(session_id, self._base_message_to_dict(fallback_msg))
            last_content = fallback
            yield {
                "event": "agent_message",
                "data": {
                    "agent_name": final_agent,
                    "content": fallback,
                    "disabled_agent": last_disabled_agent,
                },
            }

        elapsed = time.time() - start_time
        latency_ms = int(elapsed * 1000)
        await self._write_message_logs(
            session_id=session_id,
            user_id=user_id,
            agent=final_agent,
            user_message_length=len(message),
            assistant_message_length=len(last_content),
            latency_ms=latency_ms,
        )

        yield {
            "event": "done",
            "data": {
                "final_agent": final_agent,
                "transfer_occurred": transfer_count > 0,
                "disabled_agent": last_disabled_agent,
            },
        }

    async def _resolve_chatwoot_system_user(self) -> Optional[UUID]:
        """Resolve the system user that owns Chatwoot-generated artifacts.

        Chatwoot conversations are operator-managed: artifacts created during
        them are owned by the first super-admin account. The lookup is cached
        on the service instance after the first call.
        """
        if self._chatwoot_system_user_id is not None:
            return self._chatwoot_system_user_id

        try:
            from sqlalchemy import select

            from swarm.database.models.user import User
            from swarm.database.session import get_session

            async for session in get_session():
                stmt = select(User).where(User.role == UserRole.SUPER_ADMIN).order_by(User.created_at).limit(1)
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
