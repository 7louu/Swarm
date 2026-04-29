import logging
import time

from langchain_core.runnables import RunnableConfig

from swarm.agents.errors import AgentExecutionError, AgentLLMError
from swarm.agents.router_classifier import classify
from swarm.agents.state import AgentState
from swarm.api.services.feature_flags import CLASSIFICATION_TO_FLAG, FeatureFlagService


async def router_agent_node(state: AgentState, config: RunnableConfig) -> dict:
    start_time = time.time()
    session_id = state.get("session_id", "unknown")

    try:
        # D+1: Increment transfer count on re-entry from another agent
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

        keyword_result = classify(user_message)
        classification = keyword_result.classification
        confidence = keyword_result.confidence

        logging.info(
            "Router: keyword classify -> %s (confidence=%.2f, hits=%d)",
            classification,
            confidence,
            len(keyword_result.matched_keywords),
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
