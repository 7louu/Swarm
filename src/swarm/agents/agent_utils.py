import hashlib
import logging
import re
import time
from typing import Optional
from uuid import UUID

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from sqlalchemy import select

from swarm.agents.state import AgentState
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
RAG_TOP_K = 5

TRANSFER_PATTERN = re.compile(r"\[TRANSFER\]")

TRANSFER_FALLBACK_PHRASES = [
    "not my area",
    "outside my expertise",
    "different department",
    "transfer you to",
    "let me route you",
    "the sales team",
    "the support team",
    "the project management team",
]

_FALLBACK_PATTERN = re.compile(
    "|".join(re.escape(phrase) for phrase in TRANSFER_FALLBACK_PHRASES),
    re.IGNORECASE,
)

SANITIZED_ERROR_MESSAGE = (
    "An error occurred while processing your request. Let me transfer you to someone who can help."
)


def detect_transfer(content: str) -> bool:
    if TRANSFER_PATTERN.search(content):
        return True
    if _FALLBACK_PATTERN.search(content):
        return True
    return False


def strip_transfer_signal(content: str) -> str:
    cleaned = TRANSFER_PATTERN.sub("", content)
    return cleaned.strip()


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
) -> dict:
    session_id = state.get("session_id", "unknown")

    try:
        configurable = config["configurable"]
        redis_store: RedisStore = configurable["redis_store"]
        llm_service: BaseLLMService = configurable["llm_service"]
        llm_config: Optional[LLMIntegrationConfig] = configurable.get("llm_config")
        tool_registry: ToolRegistry = configurable["tool_registry"]
        context_builder: ContextBuilder = configurable["context_builder"]
        qdrant_service: Optional[QdrantService] = configurable.get("qdrant_service")
        user_id = configurable.get("user_id")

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

            # 4. Build system prompt
            system_prompt = context_builder.get_system_prompt(prompt_template_name, context)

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

            # 6. Get tools and bind them to the LLM via the standard
            # langchain `bind_tools` path. This converts tools to the OpenAI
            # tool-call schema (handling `$defs`/`additionalProperties` edge
            # cases) and lets the model surface `tool_calls` reliably for
            # both Groq and the local backend.
            get_tools = getattr(tool_registry, tool_getter_method)
            tools = get_tools(session, user_id=user_id)
            tool_map = {t.name: t for t in tools}
            llm_with_tools = llm.bind_tools(tools) if tools else llm

            # 7. Build initial messages
            # Keep only the most recent turns so the conversation history never
            # exceeds the context window on the GPU. We retain the last 10
            # messages (5 user+assistant pairs) which is enough for coherent
            # multi-turn dialogue while staying well within a 4096-token budget.
            MAX_HISTORY_MESSAGES = 10
            history = list(state["messages"])
            if len(history) > MAX_HISTORY_MESSAGES:
                history = history[-MAX_HISTORY_MESSAGES:]
            messages = [SystemMessage(content=system_prompt)] + history
            new_messages: list = []

            # 8. Tool execution loop
            for iteration in range(MAX_TOOL_ITERATIONS):
                response = await llm_with_tools.ainvoke(messages)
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

                for tool_call in response.tool_calls:
                    tool_name = tool_call["name"]
                    tool_args = tool_call["args"]
                    tool_call_id = tool_call["id"]

                    tool_instance = tool_map.get(tool_name)
                    if tool_instance is None:
                        tool_result = ToolMessage(
                            content=f"Error: tool '{tool_name}' not found.",
                            tool_call_id=tool_call_id,
                            name=tool_name,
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
                        tool_start = time.perf_counter()
                        try:
                            result = await tool_instance._arun(**tool_args)
                            tool_result = ToolMessage(
                                content=str(result),
                                tool_call_id=tool_call_id,
                                name=tool_name,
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
            else:
                logging.warning(
                    "%s: tool loop cap (%d) reached",
                    agent_name,
                    MAX_TOOL_ITERATIONS,
                    extra={"session_id": session_id},
                )

        # 8. Detect transfer signal in the last AI message
        last_ai_content = ""
        for msg in reversed(new_messages):
            if isinstance(msg, AIMessage):
                last_ai_content = msg.content
                break

        transfer_requested = detect_transfer(last_ai_content)

        if transfer_requested:
            cleaned = strip_transfer_signal(last_ai_content)
            for i in range(len(new_messages) - 1, -1, -1):
                if isinstance(new_messages[i], AIMessage):
                    msg = new_messages[i]
                    new_messages[i] = AIMessage(
                        content=cleaned,
                        tool_calls=msg.tool_calls,
                        name=msg.name,
                        additional_kwargs=msg.additional_kwargs,
                    )
                    break

        logging.info(
            "%s agent node: exit, transfer_requested=%s, new_messages=%d",
            agent_name,
            transfer_requested,
            len(new_messages),
            extra={"session_id": session_id},
        )

        return {
            "messages": new_messages,
            "current_agent": agent_name,
            "transfer_requested": transfer_requested,
        }

    except Exception as e:
        logging.exception(
            "%s agent node error: %s: %s",
            agent_name,
            type(e).__name__,
            str(e),
            extra={"session_id": session_id},
        )

        return {
            "messages": [AIMessage(content=SANITIZED_ERROR_MESSAGE)],
            "current_agent": agent_name,
            "transfer_requested": True,
        }
