import json
import logging
import time
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from langchain_core.runnables import RunnableConfig

from swarm.agents.state import AgentState
from swarm.api.services.feature_flags import CLASSIFICATION_TO_FLAG, FeatureFlagService
from swarm.prompts.context_builder import ContextBuilder
from swarm.prompts.prompt_manager import PromptManager


async def router_agent_node(state: AgentState, config: RunnableConfig) -> dict:
    start_time = time.time()
    session_id = state.get("session_id", "unknown")

    try:
        context_builder: ContextBuilder = config["configurable"]["context_builder"]
        router_llm: Any = config["configurable"]["router_llm"]
        prompt_manager: PromptManager = config["configurable"]["prompt_manager"]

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

        router_context = context_builder.build_router_context(
            user_message=user_message,
            messages=state["messages"],
        )

        logging.debug(
            "Router: context built, summary_length=%d",
            len(router_context.conversation_summary),
            extra={"session_id": session_id},
        )

        system_prompt = prompt_manager.get_system_prompt(
            agent_name="router",
            context=router_context,
        )

        logging.debug(
            "Router: system prompt rendered, length=%d",
            len(system_prompt),
            extra={"session_id": session_id},
        )

        messages: list[BaseMessage] = [SystemMessage(content=system_prompt)] + list(state["messages"])

        logging.debug(
            "Router: invoking LLM, message_count=%d",
            len(messages),
            extra={"session_id": session_id},
        )

        llm_start = time.time()
        response = await router_llm.ainvoke(messages, tool_choice="none")
        llm_elapsed = time.time() - llm_start

        logging.debug(
            "Router: LLM response received, content_length=%d, duration=%.2fs",
            len(response.content),
            llm_elapsed,
            extra={"session_id": session_id},
        )

        classification = "unknown"
        confidence = 0.0
        reasoning = ""

        try:
            response_text = response.content.strip()

            # Extract the JSON object regardless of surrounding text or markdown fences.
            start = response_text.find("{")
            end = response_text.rfind("}")
            if start != -1 and end != -1 and end > start:
                response_text = response_text[start : end + 1]

            classification_data = json.loads(response_text)

            valid_classifications = ["tech_support", "sales", "project_management", "marketing"]
            extracted_classification = classification_data.get("classification", "").strip()

            if extracted_classification in valid_classifications:
                classification = extracted_classification
                confidence = 0.95
                reasoning = classification_data.get("reasoning", "")

                logging.info(
                    "Router: classification=%s, confidence=%.2f, reasoning=%s",
                    classification,
                    confidence,
                    reasoning,
                    extra={"session_id": session_id},
                )
            else:
                logging.warning(
                    "Router: invalid classification returned: %s",
                    extracted_classification,
                    extra={"session_id": session_id},
                )
                classification = "unknown"
                confidence = 0.0

        except (json.JSONDecodeError, KeyError, AttributeError) as e:
            logging.error(
                "Router: JSON parse error: %s: %s",
                type(e).__name__,
                str(e),
                extra={"session_id": session_id},
            )
            classification = "unknown"
            confidence = 0.0

        if confidence < 0.7:
            logging.warning(
                "Router: low confidence (%.2f), overriding to unknown",
                confidence,
                extra={"session_id": session_id},
            )
            classification = "unknown"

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

        return {
            "messages": [AIMessage(content="[Router configuration error. Please contact support.]")],
            "classification": "unknown",
            "classification_confidence": 0.0,
            "current_agent": "router",
            "transfer_requested": False,
            "transfer_count": state.get("transfer_count", 0),
        }

    except Exception as e:
        elapsed = time.time() - start_time
        logging.exception(
            "Router node error: %s: %s",
            type(e).__name__,
            str(e),
            extra={"session_id": session_id, "duration_seconds": elapsed},
        )

        return {
            "messages": [AIMessage(content="[An error occurred. Please try again.]")],
            "classification": "unknown",
            "classification_confidence": 0.0,
            "current_agent": "router",
            "transfer_requested": False,
            "transfer_count": state.get("transfer_count", 0),
        }
