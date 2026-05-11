import asyncio
import json
import logging
import re
import time
from datetime import datetime, timezone
from typing import Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt as lg_interrupt

from swarm.agents.errors import AgentExecutionError, AgentLLMError
from swarm.agents.registry import AGENT_REGISTRY, FINISH, get_display_name, resolve_agent_name
from swarm.agents.state import AgentState, HandoffContext, TrailEntry
from swarm.api.services.feature_flags import FeatureFlagService

DEFAULT_LLM_TIMEOUT_SECONDS = 60.0

# Allowed values in the LLM's "next_agent" output, before alias resolution.
_VALID_NEXT_AGENT_LABELS: frozenset[str] = frozenset(
    list(AGENT_REGISTRY.keys())
    + [alias for spec in AGENT_REGISTRY.values() for alias in spec.classification_aliases]
    + [FINISH, "unknown"]
)

_JSON_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)

# Maximum hops bound; enforced by the supervisor itself so it stays a single
# source of truth.
MAX_HOPS: int = 6

# Sentinel resume value used by ConversationService.cancel_interrupt when the
# user dismisses an HITL clarification prompt. The supervisor short-circuits
# to a silent finish (no apology bubble, no further LLM calls) when it sees
# this value coming back from `interrupt()`.
DISMISS_SENTINEL: str = "__swarm_dismiss__"


_DISABLED_AGENT_TEMPLATE: str = (
    "The {display_name} specialist is currently unavailable. Please try again later or contact our team directly."
)

_UNKNOWN_TEMPLATE: str = (
    "I couldn't tell which specialist should handle that. "
    "I can help with:\n"
    "- Tech support (bugs, errors, deployments, infrastructure)\n"
    "- Sales (pricing, plans, demos, product info)\n"
    "- Project management (tasks, deadlines, sprints, status)\n"
    "- Marketing (LinkedIn posts, content, campaigns)\n\n"
    "Could you rephrase your question with a bit more detail?"
)

_HOP_BUDGET_TEMPLATE: str = (
    "I've consulted several specialists but couldn't converge on a complete "
    "answer for this turn. Could you rephrase or focus the question?"
)


def _extract_next_agent(raw: str) -> Optional[str]:
    if not raw:
        return None

    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if "\n" in text:
            text = text.split("\n", 1)[1]

    match = _JSON_OBJECT_RE.search(text)
    if match is None:
        return None

    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None

    if not isinstance(payload, dict):
        return None

    label = payload.get("next_agent")
    if not isinstance(label, str):
        return None

    label = label.strip()
    # Normalize FINISH casing — the prompt uses uppercase but be lenient.
    if label.upper() == FINISH:
        return FINISH
    label = label.lower()
    if label not in _VALID_NEXT_AGENT_LABELS:
        return None
    return label


def _last_human_message(messages: list) -> str:
    for msg in reversed(messages):
        if hasattr(msg, "type") and msg.type == "human":
            return msg.content or ""
    return ""


def _last_specialist_message(messages: list, trail: list) -> Optional[str]:
    if not trail:
        return None
    for msg in reversed(messages):
        if hasattr(msg, "type") and msg.type == "ai":
            content = getattr(msg, "content", "") or ""
            if content:
                return content
    return None


async def _check_feature_flag(
    feature_flag_service: Optional[FeatureFlagService],
    agent_name: str,
    session_id: str,
) -> bool:
    if feature_flag_service is None:
        return True
    spec = AGENT_REGISTRY.get(agent_name)
    if spec is None:
        return True
    try:
        return await feature_flag_service.is_enabled(spec.feature_flag, default=True)
    except Exception as flag_exc:
        logging.warning(
            "Supervisor: feature flag lookup failed, allowing agent: %s: %s",
            type(flag_exc).__name__,
            str(flag_exc),
            extra={"session_id": session_id, "flag_key": spec.feature_flag},
        )
        return True


def _make_trail_entry(
    hop: int,
    from_agent: Optional[str],
    to_agent: str,
    reason: str,
) -> TrailEntry:
    return {
        "hop": hop,
        "from_agent": from_agent,
        "to_agent": to_agent,
        "reason": reason,
        "ts": datetime.now(timezone.utc).isoformat(),
    }


def _build_finish_update(
    hop_count: int,
    from_agent: Optional[str],
    reason: str,
    summary: str,
    apology_message: Optional[str],
    disabled_agent: Optional[str] = None,
) -> dict:
    handoff: HandoffContext = {
        "reason": reason,
        "summary": summary,
        "from_agent": from_agent,
    }
    update: dict = {
        "next_agent": FINISH,
        "handoff_context": handoff,
        "agent_trail": [_make_trail_entry(hop_count, from_agent, FINISH, reason)],
        "hop_count": hop_count,
        "current_agent": "supervisor",
        "disabled_agent": disabled_agent,
    }
    if apology_message:
        update["messages"] = [AIMessage(content=apology_message)]
    return update


async def supervisor_node(state: AgentState, config: RunnableConfig) -> dict:
    start_time = time.time()
    session_id = state.get("session_id", "unknown")
    hop_count = state.get("hop_count", 0) + 1
    trail = state.get("agent_trail", []) or []
    previous_agent = state.get("current_agent")
    from_agent = previous_agent if previous_agent and previous_agent != "supervisor" else None

    logging.info(
        "Supervisor: start",
        extra={
            "session_id": session_id,
            "message_count": len(state.get("messages", [])),
            "hop_count": hop_count,
            "trail_length": len(trail),
        },
    )

    # Hop-budget guard. Enforced before any LLM call.
    if hop_count > MAX_HOPS:
        logging.warning(
            "Supervisor: hop budget exceeded, forcing FINISH",
            extra={"session_id": session_id, "hop_count": hop_count, "max_hops": MAX_HOPS},
        )
        return _build_finish_update(
            hop_count=hop_count,
            from_agent=from_agent,
            reason="hop_budget_exceeded",
            summary=f"hop budget {MAX_HOPS} reached",
            apology_message=_HOP_BUDGET_TEMPLATE,
        )

    user_message = _last_human_message(state.get("messages", []))
    if not user_message:
        logging.warning("Supervisor: no human message in state", extra={"session_id": session_id})
        user_message = "[No user message provided]"

    configurable = config["configurable"]
    supervisor_llm = configurable.get("supervisor_llm")
    context_builder = configurable.get("context_builder")
    llm_config = configurable.get("llm_config")
    if supervisor_llm is None or context_builder is None:
        raise AgentExecutionError(
            "Supervisor configuration error: supervisor_llm and context_builder are required",
            code="agent_misconfigured",
        )
    llm_timeout = (
        llm_config.agent_llm_timeout_seconds
        if llm_config is not None and hasattr(llm_config, "agent_llm_timeout_seconds")
        else DEFAULT_LLM_TIMEOUT_SECONDS
    )

    last_excerpt = _last_specialist_message(state.get("messages", []), trail)
    incoming_handoff = state.get("handoff_context")
    pending_handoff: Optional[dict] = None
    if isinstance(incoming_handoff, dict) and incoming_handoff.get("reason") in (
        "handoff_request",
        "specialist_error",
        "timeout",
    ):
        pending_handoff = incoming_handoff
    supervisor_context = context_builder.build_supervisor_context(
        user_message=user_message,
        messages=state.get("messages", []),
        agent_trail=trail,
        last_specialist_message=last_excerpt,
        hop_count=hop_count,
        pending_handoff=pending_handoff,
    )
    system_prompt = context_builder.get_system_prompt("supervisor", supervisor_context)
    llm_messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content="Decide which specialist should handle this next."),
    ]

    try:
        response = await asyncio.wait_for(supervisor_llm.ainvoke(llm_messages), timeout=llm_timeout)
    except asyncio.TimeoutError:
        logging.warning(
            "Supervisor: LLM call timed out after %.1fs; finishing turn",
            llm_timeout,
            extra={"session_id": session_id},
        )
        return _build_finish_update(
            hop_count=hop_count,
            from_agent=from_agent,
            reason="supervisor_timeout",
            summary=f"supervisor LLM call exceeded {llm_timeout:.0f}s",
            apology_message=_HOP_BUDGET_TEMPLATE,
        )
    except Exception as llm_exc:
        logging.exception(
            "Supervisor: LLM invocation failed: %s: %s",
            type(llm_exc).__name__,
            str(llm_exc),
            extra={"session_id": session_id},
        )
        raise AgentLLMError(f"Supervisor LLM call failed: {type(llm_exc).__name__}: {llm_exc}") from llm_exc

    raw_content = getattr(response, "content", "") or ""
    raw_label = _extract_next_agent(raw_content)

    if raw_label is None:
        logging.warning(
            "Supervisor: failed to parse next_agent, treating as unknown",
            extra={"session_id": session_id, "raw_response": raw_content[:500]},
        )
        return _build_finish_update(
            hop_count=hop_count,
            from_agent=from_agent,
            reason="parse_error",
            summary="LLM did not return a valid next_agent",
            apology_message=_UNKNOWN_TEMPLATE,
        )

    if raw_label == FINISH:
        logging.info("Supervisor: FINISH", extra={"session_id": session_id})
        return _build_finish_update(
            hop_count=hop_count,
            from_agent=from_agent,
            reason="completed",
            summary="supervisor declared turn complete",
            apology_message=None,
        )

    if raw_label == "unknown":
        logging.info(
            "Supervisor: unknown intent, requesting clarification",
            extra={"session_id": session_id, "hop_count": hop_count},
        )
        # Pause the graph and ask the user a clarifying question. The
        # frontend reads the question from the checkpoint snapshot via
        # `aget_state` and renders an HITL prompt. On resume, the user's
        # response has already been appended to `messages` via
        # `aupdate_state` in `resume_web_message`; this node re-runs from
        # the top, the LLM is re-invoked with the clarification, and
        # routes correctly. If the LLM STILL cannot classify after one
        # round, fall back to the apology to avoid an infinite loop.
        _user_clarification = lg_interrupt({"question": _UNKNOWN_TEMPLATE, "hop": hop_count})
        # User dismissed the clarification: end the turn silently.
        if _user_clarification == DISMISS_SENTINEL:
            logging.info(
                "Supervisor: HITL dismissed by user, ending turn silently",
                extra={"session_id": session_id, "hop_count": hop_count},
            )
            return _build_finish_update(
                hop_count=hop_count,
                from_agent=from_agent,
                reason="hitl_dismissed",
                summary="user dismissed clarification prompt",
                apology_message=None,
            )
        return _build_finish_update(
            hop_count=hop_count,
            from_agent=from_agent,
            reason="out_of_domain_after_clarify",
            summary="LLM still could not classify after clarification",
            apology_message=_UNKNOWN_TEMPLATE,
        )

    # Resolve aliases (e.g. "project_management" -> "project_manager").
    canonical = resolve_agent_name(raw_label)
    if canonical is None:
        # Should not happen given _VALID_NEXT_AGENT_LABELS, but defensive.
        logging.warning(
            "Supervisor: unresolvable label '%s', falling back to unknown",
            raw_label,
            extra={"session_id": session_id},
        )
        return _build_finish_update(
            hop_count=hop_count,
            from_agent=from_agent,
            reason="out_of_domain",
            summary=f"unresolvable label {raw_label!r}",
            apology_message=_UNKNOWN_TEMPLATE,
        )

    # Feature-flag check.
    feature_flag_service = configurable.get("feature_flag_service")
    enabled = await _check_feature_flag(feature_flag_service, canonical, session_id)
    if not enabled:
        logging.info(
            "Supervisor: agent disabled by flag, finishing",
            extra={"session_id": session_id, "agent": canonical},
        )
        return _build_finish_update(
            hop_count=hop_count,
            from_agent=from_agent,
            reason="agent_disabled",
            summary=f"{canonical} is disabled by feature flag",
            apology_message=_DISABLED_AGENT_TEMPLATE.format(display_name=get_display_name(canonical)),
            disabled_agent=canonical,
        )

    # Happy path: route to the chosen specialist.
    handoff: HandoffContext = {
        "reason": "initial_route" if from_agent is None else "supervisor_route",
        "summary": f"supervisor selected {canonical}",
        "from_agent": from_agent,
    }
    elapsed = time.time() - start_time
    logging.info(
        "Supervisor: route -> %s (hop=%d, %.3fs)",
        canonical,
        hop_count,
        elapsed,
        extra={"session_id": session_id},
    )
    return {
        "next_agent": canonical,
        "handoff_context": handoff,
        "agent_trail": [_make_trail_entry(hop_count, from_agent, canonical, handoff["reason"])],
        "hop_count": hop_count,
        "current_agent": "supervisor",
        "disabled_agent": None,
    }
