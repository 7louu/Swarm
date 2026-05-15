import asyncio
import dataclasses
import hashlib
import json
import logging
import time
from typing import Any, Optional
from uuid import UUID

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.config import get_stream_writer
from langgraph.graph import END
from langgraph.types import Command
from sqlalchemy import select

from swarm.agents.handoff_tools import (
    FINISH_TURN_TOOL_NAME,
    REQUEST_HANDOFF_TOOL_NAME,
    FinishTurnTool,
    RequestHandoffTool,
)
from swarm.agents.registry import AGENT_REGISTRY, get_display_name
from swarm.agents.state import AgentState
from swarm.agents.tool_labels import get_tool_label
from swarm.agents.tool_registry import ToolRegistry
from swarm.database.models.user_agent_preference import UserAgentPreference
from swarm.integrations.llm.base import BaseLLMService
from swarm.integrations.llm.chat_model_factory import make_chat_model
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.local_qwen_chat_model import (
    LocalQwenChatModel,
)
from swarm.integrations.qdrant.client import QdrantService, SearchResult
from swarm.memory import RedisStore
from swarm.prompts.context_builder import ContextBuilder

MAX_TOOL_ITERATIONS = 5
RAG_TOP_K = 2

# Cap for the full-text knowledge fallback when Qdrant RAG is unavailable.
# Prevents 30k+ char domain dumps from blowing the context window and
# burning rate-limit budget on every turn.
MAX_KB_FALLBACK_CHARS = 1500

# PR 3 (M10c/M10d) timeout fallbacks. Effective values come from
# LLMIntegrationConfig.agent_llm_timeout_seconds / agent_tool_timeout_seconds;
# these constants are only used when no llm_config is supplied (mostly tests).
DEFAULT_LLM_TIMEOUT_SECONDS = 60.0
DEFAULT_TOOL_TIMEOUT_SECONDS = 30.0

SANITIZED_ERROR_MESSAGE = "I ran into an unexpected problem handling that. Please try again in a moment."

# Appended to every specialist's system prompt; teaches the model the two
# structured handoff tools used by the supervisor graph.
HANDOFF_INSTRUCTIONS: str = """

## Multi-agent collaboration tools

You are one specialist on a team. Two structured tools coordinate the team:

- `finish_turn(summary)` — call when you have fully answered the user's question and no
  further specialist is needed. `summary` is a one-sentence audit note (not shown to
  the user).
- `request_handoff(target_agent, reason, context_summary)` — call when the user's
  request is outside your expertise. `target_agent` must be one of:
  tech_support, sales, project_manager, marketing. Explain why and what the next
  specialist needs to know.

Rules:

1. End every turn by calling exactly one of these tools. Default to `finish_turn`
   when the answer is complete.
2. Place the tool call in the same response that contains your user-facing reply.
3. Never mention these tools, the orchestrator, or other specialists in your
   user-facing message — the user does not see this layer.
4. Do not call both tools in the same turn.
"""


def _extract_last_user_message(messages: list) -> Optional[str]:
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            content = getattr(msg, "content", "")
            if isinstance(content, str) and content.strip():
                return content
    return None


def _format_rag_results(results: list[SearchResult]) -> str:
    if not results:
        return ""
    sections: list[str] = []
    for idx, hit in enumerate(results, start=1):
        title = hit.metadata.get("section_title") or "section"
        source = hit.metadata.get("filename") or "unknown"
        sections.append(f"[{idx}] {title} (source: {source})\n{hit.document}")
    return "\n\n---\n\n".join(sections)


def _emit_tool_event(name: str, data: dict) -> None:
    try:
        writer = get_stream_writer()
    except Exception:
        return
    try:
        writer({"name": name, "data": data})
    except Exception:
        # Writer failures must never break agent execution.
        pass


def _format_tool_result(result: Any) -> str:
    if result is None:
        return ""
    if isinstance(result, str):
        return result
    if dataclasses.is_dataclass(result) and not isinstance(result, type):
        try:
            return json.dumps(dataclasses.asdict(result), default=str, ensure_ascii=False)
        except Exception:
            return str(result)
    if isinstance(result, (dict, list, tuple)):
        try:
            return json.dumps(result, default=str, ensure_ascii=False)
        except Exception:
            return str(result)
    return str(result)


async def _retrieve_knowledge(
    domain: str,
    user_message: Optional[str],
    qdrant_service: Optional[QdrantService],
    redis_store: RedisStore,
    session_id: str,
) -> Optional[str]:
    if qdrant_service is not None and user_message:
        query_hash = hashlib.sha256(user_message.encode("utf-8")).hexdigest()[:16]
        try:
            cached = await redis_store.get_rag_cache(domain, query_hash)
        except Exception as exc:
            logging.warning(
                "RAG cache read failed for domain '%s': %s",
                domain,
                exc,
                extra={"session_id": session_id},
            )
            cached = None
        if cached is not None:
            logging.debug(
                "%s: RAG cache hit (size=%d)",
                domain,
                len(cached),
                extra={"session_id": session_id},
            )
            return cached
        try:
            results = await qdrant_service.search_async(
                domain=domain,
                query_text=user_message,
                limit=RAG_TOP_K,
            )
            formatted = _format_rag_results(results)
            if formatted:
                try:
                    await redis_store.set_rag_cache(domain, query_hash, formatted)
                except Exception as exc:
                    logging.warning(
                        "RAG cache write failed for domain '%s': %s",
                        domain,
                        exc,
                        extra={"session_id": session_id},
                    )
                logging.debug(
                    "%s: RAG retrieved %d chunks (size=%d)",
                    domain,
                    len(results),
                    len(formatted),
                    extra={"session_id": session_id},
                )
                return formatted
        except Exception as exc:
            logging.warning(
                "Qdrant search failed for domain '%s': %s; falling back to full-text cache",
                domain,
                exc,
                extra={"session_id": session_id},
            )

    full_text = await redis_store.get_knowledge(domain)
    if full_text:
        if len(full_text) > MAX_KB_FALLBACK_CHARS:
            full_text = full_text[:MAX_KB_FALLBACK_CHARS] + "\n[...truncated]"
        logging.debug(
            "%s: full-text knowledge fallback (size=%d)",
            domain,
            len(full_text),
            extra={"session_id": session_id},
        )
        return full_text
    return None


async def _log_tool_call(
    session,
    *,
    session_id: str,
    user_id: Optional[UUID],
    agent: str,
    tool_name: str,
    latency_ms: int,
    success: bool,
    error_message: Optional[str],
) -> None:
    """Best-effort tool_call_log write on the active agent-node session.

    Uses the same session that executes the tool so the audit entry is
    part of the same commit boundary; swallow errors so observability
    cannot break the agent loop.
    """
    try:
        from swarm.database.models.tool_call_log import ToolCallLog

        session.add(
            ToolCallLog(
                session_id=session_id,
                user_id=user_id,
                agent=agent,
                tool_name=tool_name,
                latency_ms=latency_ms,
                success=success,
                error_message=error_message,
            )
        )
    except Exception as exc:
        logging.warning("tool_call_log write failed: %s", exc)


async def execute_agent_node(
    state: AgentState,
    config: RunnableConfig,
    agent_name: str,
    domain: str,
    prompt_template_name: str,
    context_builder_method: str,
    tool_getter_method: str,
    adapter_name: Optional[str] = None,
) -> dict | Command:
    session_id = state.get("session_id", "unknown")
    configurable = config["configurable"]

    try:
        redis_store: RedisStore = configurable["redis_store"]
        llm_service: BaseLLMService = configurable["llm_service"]
        llm_config: Optional[LLMIntegrationConfig] = configurable.get("llm_config")
        tool_registry: ToolRegistry = configurable["tool_registry"]
        context_builder: ContextBuilder = configurable["context_builder"]
        qdrant_service: Optional[QdrantService] = configurable.get("qdrant_service")
        user_id = configurable.get("user_id")

        llm_timeout = llm_config.agent_llm_timeout_seconds if llm_config is not None else DEFAULT_LLM_TIMEOUT_SECONDS
        tool_timeout = llm_config.agent_tool_timeout_seconds if llm_config is not None else DEFAULT_TOOL_TIMEOUT_SECONDS

        logging.info(
            "%s agent node: start",
            agent_name,
            extra={
                "session_id": session_id,
                "agent_name": agent_name,
                "message_count": len(state["messages"]),
            },
        )

        # 1. Retrieve domain knowledge: Qdrant semantic search (RAG) with
        # a Redis L1 cache, falling back to the full-text Redis cache, then
        # to the file-system loader inside the context builder.
        user_message_text = _extract_last_user_message(state["messages"])
        knowledge = await _retrieve_knowledge(
            domain=domain,
            user_message=user_message_text,
            qdrant_service=qdrant_service,
            redis_store=redis_store,
            session_id=session_id,
        )

        finish_signal: Optional[dict] = None
        handoff_signal: Optional[dict] = None

        async with tool_registry.session_factory() as session:
            # 2. Fetch per-user agent preference
            user_pref: Optional[UserAgentPreference] = None
            if user_id is not None:
                result = await session.execute(
                    select(UserAgentPreference).where(
                        UserAgentPreference.user_id == user_id,
                        UserAgentPreference.agent_name == agent_name,
                    )
                )
                user_pref = result.scalar_one_or_none()

            # 3. Build context with knowledge override + user preferences
            build_context = getattr(context_builder, context_builder_method)
            context = build_context(knowledge_override=knowledge, user_pref=user_pref)

            # 4. Build system prompt; specialists always run under the
            # supervisor graph so the handoff instructions are always added.
            system_prompt = context_builder.get_system_prompt(prompt_template_name, context)
            system_prompt = system_prompt + HANDOFF_INSTRUCTIONS

            # 5. Create LLM instance.
            # Direct LocalQwenChatModel construction is preserved for the
            # transformers / ollama backends so existing tests that patch
            # `swarm.agents.agent_utils.LocalQwenChatModel` keep working.
            # Hosted backends (groq) are routed through make_chat_model.
            backend = llm_config.local_llm_backend if llm_config is not None else "transformers"
            if backend == "groq":
                llm = make_chat_model("agent", llm_config, llm_service=llm_service, adapter_name=adapter_name)
            else:
                llm = LocalQwenChatModel(llm_service=llm_service, adapter_name=adapter_name)

            # 6. Get tools and bind them to the LLM. Inject the two handoff
            # signal tools at the call site (instead of polluting ToolRegistry
            # methods) so the registry stays a pure source of domain tools.
            get_tools = getattr(tool_registry, tool_getter_method)
            tools = list(get_tools(session, user_id=user_id))
            tools.append(FinishTurnTool())
            tools.append(RequestHandoffTool())
            tool_map = {t.name: t for t in tools}
            llm_with_tools = llm.bind_tools(tools) if tools else llm

            # 7. Build initial messages
            # Cap history to prevent context from ballooning across turns.
            # 6 messages covers roughly one prior agent turn with tool calls,
            # which is enough for short-term continuity without carrying stale
            # cross-turn noise into every LLM call.
            MAX_HISTORY_MESSAGES = 6
            history = list(state["messages"])
            if len(history) > MAX_HISTORY_MESSAGES:
                history = history[-MAX_HISTORY_MESSAGES:]
            messages = [SystemMessage(content=system_prompt)] + history
            new_messages: list = []

            # 8. Tool execution loop. Each LLM call is bounded by llm_timeout
            # and each tool call by tool_timeout (M10c/M10d). On supervisor
            # timeout we fall through to the outer except handler so the
            # specialist hands back to the supervisor with reason="timeout".
            for iteration in range(MAX_TOOL_ITERATIONS):
                response = await asyncio.wait_for(
                    llm_with_tools.ainvoke(messages),
                    timeout=llm_timeout,
                )
                messages.append(response)
                new_messages.append(response)

                if not response.tool_calls:
                    break

                logging.debug(
                    "%s: tool calls in iteration %d: %s",
                    agent_name,
                    iteration + 1,
                    [tc["name"] for tc in response.tool_calls],
                    extra={"session_id": session_id},
                )

                signal_seen_this_iteration = False
                for tool_call in response.tool_calls:
                    tool_name = tool_call["name"]
                    tool_args = tool_call["args"]
                    tool_call_id = tool_call["id"]

                    # Handoff signals: don't actually execute anything, just
                    # capture the args. We still need a corresponding
                    # ToolMessage so the chat history stays valid for any
                    # downstream LLM consumers.
                    if tool_name == FINISH_TURN_TOOL_NAME:
                        finish_signal = dict(tool_args)
                        signal_seen_this_iteration = True
                        _emit_tool_event(
                            "tool_end",
                            {
                                "call_id": tool_call_id,
                                "tool_name": tool_name,
                                "display_label": get_tool_label(tool_name),
                                "agent": agent_name,
                                "success": True,
                            },
                        )
                        ack = ToolMessage(
                            content="acknowledged",
                            tool_call_id=tool_call_id,
                            name=tool_name,
                        )
                        messages.append(ack)
                        new_messages.append(ack)
                        continue

                    if tool_name == REQUEST_HANDOFF_TOOL_NAME:
                        target = tool_args.get("target_agent")
                        if target in AGENT_REGISTRY:
                            handoff_signal = dict(tool_args)
                            signal_seen_this_iteration = True
                            ack_content = "acknowledged"
                            handoff_label = f"Handing off to {get_display_name(target)}"
                        else:
                            # Invalid target: surface error in tool message
                            # so the LLM can correct on the next iteration.
                            ack_content = f"Error: unknown target_agent '{target}'. Valid: " + ", ".join(
                                sorted(AGENT_REGISTRY.keys())
                            )
                            handoff_label = get_tool_label(tool_name)
                        _emit_tool_event(
                            "tool_end",
                            {
                                "call_id": tool_call_id,
                                "tool_name": tool_name,
                                "display_label": handoff_label,
                                "agent": agent_name,
                                "success": target in AGENT_REGISTRY,
                            },
                        )
                        ack = ToolMessage(
                            content=ack_content,
                            tool_call_id=tool_call_id,
                            name=tool_name,
                        )
                        messages.append(ack)
                        new_messages.append(ack)
                        continue

                    # Normal domain tool execution path
                    tool_instance = tool_map.get(tool_name)
                    if tool_instance is None:
                        tool_result = ToolMessage(
                            content=f"Error: tool '{tool_name}' not found.",
                            tool_call_id=tool_call_id,
                            name=tool_name,
                        )
                        _emit_tool_event(
                            "tool_end",
                            {
                                "call_id": tool_call_id,
                                "tool_name": tool_name,
                                "display_label": get_tool_label(tool_name),
                                "agent": agent_name,
                                "success": False,
                            },
                        )
                        await _log_tool_call(
                            session,
                            session_id=session_id,
                            user_id=user_id,
                            agent=agent_name,
                            tool_name=tool_name,
                            latency_ms=0,
                            success=False,
                            error_message="ToolNotFound",
                        )
                    else:
                        _emit_tool_event(
                            "tool_start",
                            {
                                "call_id": tool_call_id,
                                "tool_name": tool_name,
                                "display_label": get_tool_label(tool_name),
                                "agent": agent_name,
                            },
                        )
                        tool_start = time.perf_counter()
                        try:
                            result = await asyncio.wait_for(
                                tool_instance._arun(**tool_args),
                                timeout=tool_timeout,
                            )
                            tool_result = ToolMessage(
                                content=_format_tool_result(result),
                                tool_call_id=tool_call_id,
                                name=tool_name,
                            )
                            _emit_tool_event(
                                "tool_end",
                                {
                                    "call_id": tool_call_id,
                                    "tool_name": tool_name,
                                    "display_label": get_tool_label(tool_name),
                                    "agent": agent_name,
                                    "success": True,
                                },
                            )
                            await _log_tool_call(
                                session,
                                session_id=session_id,
                                user_id=user_id,
                                agent=agent_name,
                                tool_name=tool_name,
                                latency_ms=int((time.perf_counter() - tool_start) * 1000),
                                success=True,
                                error_message=None,
                            )
                        except asyncio.TimeoutError:
                            logging.warning(
                                "%s: tool '%s' timed out after %.1fs",
                                agent_name,
                                tool_name,
                                tool_timeout,
                                extra={"session_id": session_id},
                            )
                            tool_result = ToolMessage(
                                content=(
                                    f"Error: tool '{tool_name}' timed out after "
                                    f"{tool_timeout:.0f}s; please try a different approach."
                                ),
                                tool_call_id=tool_call_id,
                                name=tool_name,
                            )
                            _emit_tool_event(
                                "tool_end",
                                {
                                    "call_id": tool_call_id,
                                    "tool_name": tool_name,
                                    "display_label": get_tool_label(tool_name),
                                    "agent": agent_name,
                                    "success": False,
                                },
                            )
                            await _log_tool_call(
                                session,
                                session_id=session_id,
                                user_id=user_id,
                                agent=agent_name,
                                tool_name=tool_name,
                                latency_ms=int((time.perf_counter() - tool_start) * 1000),
                                success=False,
                                error_message="TimeoutError",
                            )
                        except Exception as tool_err:
                            logging.warning(
                                "%s: tool '%s' raised %s: %s",
                                agent_name,
                                tool_name,
                                type(tool_err).__name__,
                                str(tool_err),
                                extra={"session_id": session_id},
                            )
                            tool_result = ToolMessage(
                                content=f"Error executing tool: {type(tool_err).__name__}",
                                tool_call_id=tool_call_id,
                                name=tool_name,
                            )
                            _emit_tool_event(
                                "tool_end",
                                {
                                    "call_id": tool_call_id,
                                    "tool_name": tool_name,
                                    "display_label": get_tool_label(tool_name),
                                    "agent": agent_name,
                                    "success": False,
                                },
                            )
                            await _log_tool_call(
                                session,
                                session_id=session_id,
                                user_id=user_id,
                                agent=agent_name,
                                tool_name=tool_name,
                                latency_ms=int((time.perf_counter() - tool_start) * 1000),
                                success=False,
                                error_message=type(tool_err).__name__,
                            )

                    messages.append(tool_result)
                    new_messages.append(tool_result)

                await session.commit()

                # Exit the loop as soon as a routing signal is observed; we
                # don't need another LLM round to ask the user a follow-up.
                if signal_seen_this_iteration:
                    break
            else:
                logging.warning(
                    "%s: tool loop cap (%d) reached",
                    agent_name,
                    MAX_TOOL_ITERATIONS,
                    extra={"session_id": session_id},
                )

        # 9. Build the return value: a Command whose goto encodes the
        # routing decision (specialist -> supervisor by default,
        # specialist -> END on finish_turn).

        # Supervisor mode: extract a short summary for the trail/handoff_context.
        last_ai_excerpt = ""
        for msg in reversed(new_messages):
            if isinstance(msg, AIMessage) and getattr(msg, "content", ""):
                last_ai_excerpt = str(msg.content)[:300]
                break

        if finish_signal is not None:
            logging.info(
                "%s agent node: finish_turn signaled -> END",
                agent_name,
                extra={"session_id": session_id, "summary": finish_signal.get("summary")},
            )
            handoff_context = {
                "reason": "specialist_done",
                "from_agent": agent_name,
                "summary": finish_signal.get("summary") or last_ai_excerpt,
            }
            return Command(
                goto=END,
                update={
                    "messages": new_messages,
                    "current_agent": agent_name,
                    "handoff_context": handoff_context,
                    "next_agent": None,
                },
            )

        if handoff_signal is not None:
            logging.info(
                "%s agent node: request_handoff -> %s (advisory)",
                agent_name,
                handoff_signal.get("target_agent"),
                extra={
                    "session_id": session_id,
                    "reason": handoff_signal.get("reason"),
                },
            )
            handoff_context = {
                "reason": "handoff_request",
                "from_agent": agent_name,
                "target_agent": handoff_signal.get("target_agent"),
                "handoff_reason": handoff_signal.get("reason"),
                "summary": handoff_signal.get("context_summary") or last_ai_excerpt,
            }
            return Command(
                goto="supervisor",
                update={
                    "messages": new_messages,
                    "current_agent": agent_name,
                    "handoff_context": handoff_context,
                    "next_agent": None,
                },
            )

        # Default: specialist responded without a structured signal. Treat this
        # as an implicit finish_turn rather than handing back to the supervisor.
        # Routing to the supervisor here triggers a self-loop: the supervisor
        # sees a partial-looking response and re-routes to the same agent,
        # burning a full supervisor + agent round-trip (~5 000 tokens) for no
        # gain. If the agent genuinely needed a handoff it would have called
        # request_handoff.
        logging.info(
            "%s agent node: no signal, treating as implicit finish",
            agent_name,
            extra={"session_id": session_id, "new_messages": len(new_messages)},
        )
        return Command(
            goto=END,
            update={
                "messages": new_messages,
                "current_agent": agent_name,
                "handoff_context": {
                    "reason": "implicit_finish",
                    "from_agent": agent_name,
                    "summary": last_ai_excerpt,
                },
                "next_agent": None,
            },
        )

    except asyncio.TimeoutError as exc:
        logging.warning(
            "%s agent node: LLM call timed out: %s",
            agent_name,
            str(exc) or "no detail",
            extra={"session_id": session_id},
        )
        return Command(
            goto="supervisor",
            update={
                "messages": [AIMessage(content=SANITIZED_ERROR_MESSAGE)],
                "current_agent": agent_name,
                "handoff_context": {
                    "reason": "timeout",
                    "from_agent": agent_name,
                    "error_class": "TimeoutError",
                    "summary": f"{agent_name} LLM call exceeded the configured timeout",
                },
                "next_agent": None,
            },
        )

    except Exception as e:
        logging.exception(
            "%s agent node error: %s: %s",
            agent_name,
            type(e).__name__,
            str(e),
            extra={"session_id": session_id},
        )
        return Command(
            goto="supervisor",
            update={
                "messages": [AIMessage(content=SANITIZED_ERROR_MESSAGE)],
                "current_agent": agent_name,
                "handoff_context": {
                    "reason": "specialist_error",
                    "from_agent": agent_name,
                    "error_class": type(e).__name__,
                    "summary": f"{agent_name} raised {type(e).__name__}",
                },
                "next_agent": None,
            },
        )
