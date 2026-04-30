import json
import logging
import re
import time

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig

from swarm.agents.errors import AgentExecutionError, AgentLLMError
from swarm.agents.state import AgentState
from swarm.api.services.feature_flags import CLASSIFICATION_TO_FLAG, FeatureFlagService

VALID_CATEGORIES: tuple[str, ...] = ("tech_support", "sales", "project_management", "marketing")

_CONFIDENCE_VALID = 0.95
_CONFIDENCE_FALLBACK = 0.0

_JSON_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)


def _extract_classification(raw: str) -> str | None:
    if not raw:
        return None

    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        # Drop a leading language tag like "json\n".
        if "\n" in text:
            text = text.split("\n", 1)[1]

    match = _JSON_OBJECT_RE.search(text)
    if match is None:
        return None

    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None

    classification = payload.get("classification") if isinstance(payload, dict) else None
    if not isinstance(classification, str):
        return None

    classification = classification.strip().lower()
    if classification not in VALID_CATEGORIES:
        return None

    return classification


async def router_agent_node(state: AgentState, config: RunnableConfig) -> dict:
    start_time = time.time()
    session_id = state.get("session_id", "unknown")

    try:
        transfer_count = state.get("transfer_count", 0)
        if state.get("current_agent", "router") != "router":
            transfer_count += 1

        logging.info(
            "Router node: start",
            extra={
                "session_id": session_id,
                "message_count": len(state["messages"]),
                "transfer_count": transfer_count,
            },
        )

        user_message = ""
        for msg in reversed(state["messages"]):
            if hasattr(msg, "type") and msg.type == "human":
                user_message = msg.content
                break

        if not user_message:
            logging.warning(
                "Router: no user message found in state",
                extra={"session_id": session_id},
            )
            user_message = "[No user message provided]"

        configurable = config["configurable"]
        router_llm = configurable.get("router_llm")
        prompt_manager = configurable.get("prompt_manager")
        context_builder = configurable.get("context_builder")

        if router_llm is None or prompt_manager is None or context_builder is None:
            raise AgentExecutionError(
                "Router configuration error: router_llm, prompt_manager, and context_builder are required",
                code="agent_misconfigured",
            )

        router_context = context_builder.build_router_context(user_message, state["messages"])
        system_prompt = prompt_manager.get_system_prompt("router", router_context)

        llm_messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content="Classify the message above."),
        ]

        try:
            response = await router_llm.ainvoke(llm_messages)
        except Exception as llm_exc:
            logging.exception(
                "Router: LLM invocation failed: %s: %s",
                type(llm_exc).__name__,
                str(llm_exc),
                extra={"session_id": session_id},
            )
            raise AgentLLMError(f"Router LLM call failed: {type(llm_exc).__name__}: {llm_exc}") from llm_exc

        raw_content = getattr(response, "content", "") or ""
        parsed = _extract_classification(raw_content)

        if parsed is None:
            logging.warning(
                "Router: failed to parse classification from LLM response, defaulting to unknown",
                extra={"session_id": session_id, "raw_response": raw_content[:500]},
            )
            classification = "unknown"
            confidence = _CONFIDENCE_FALLBACK
        else:
            classification = parsed
            confidence = _CONFIDENCE_VALID

        logging.info(
            "Router: LLM classify -> %s (confidence=%.2f)",
            classification,
            confidence,
            extra={"session_id": session_id},
        )

        disabled_agent: str | None = None
        feature_flag_service: FeatureFlagService | None = config["configurable"].get("feature_flag_service")
        if feature_flag_service is not None and classification in CLASSIFICATION_TO_FLAG:
            flag_key = CLASSIFICATION_TO_FLAG[classification]
            try:
                flag_enabled = await feature_flag_service.is_enabled(flag_key, default=True)
            except Exception as flag_exc:
                logging.warning(
                    "Router: feature flag lookup failed, allowing agent: %s: %s",
                    type(flag_exc).__name__,
                    str(flag_exc),
                    extra={"session_id": session_id, "flag_key": flag_key},
                )
                flag_enabled = True

            if not flag_enabled:
                logging.info(
                    "Router: agent disabled by flag, overriding to unknown",
                    extra={
                        "session_id": session_id,
                        "original_classification": classification,
                        "flag_key": flag_key,
                    },
                )
                disabled_agent = classification
                classification = "unknown"

        elapsed = time.time() - start_time
        logging.info(
            "Router node: exit, classification=%s, confidence=%.2f",
            classification,
            confidence,
            extra={
                "session_id": session_id,
                "duration_seconds": elapsed,
            },
        )

        return {
            "classification": classification,
            "classification_confidence": confidence,
            "current_agent": "router",
            "transfer_requested": False,
            "transfer_count": transfer_count,
            "disabled_agent": disabled_agent,
        }

    except KeyError as e:
        elapsed = time.time() - start_time
        logging.error(
            "Router node: config key error: %s",
            str(e),
            extra={"session_id": session_id, "duration_seconds": elapsed},
        )

        raise AgentExecutionError(f"Router configuration error: missing {e}", code="agent_misconfigured") from e

    except AgentExecutionError:
        raise

    except Exception as e:
        elapsed = time.time() - start_time
        logging.exception(
            "Router node error: %s: %s",
            type(e).__name__,
            str(e),
            extra={"session_id": session_id, "duration_seconds": elapsed},
        )
        raise AgentLLMError(f"Router LLM call failed: {type(e).__name__}: {e}") from e
