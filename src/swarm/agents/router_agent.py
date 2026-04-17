import json
import logging
import time
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage

from swarm.agents.state import AgentState
from swarm.prompts.context_builder import ContextBuilder
from swarm.prompts.prompt_manager import PromptManager


async def router_agent_node(state: AgentState, config: dict) -> dict:
    start_time = time.time()
    session_id = state.get("session_id", "unknown")

    try:
        context_builder: ContextBuilder = config["configurable"]["context_builder"]
        router_llm: Any = config["configurable"]["router_llm"]
        prompt_manager: PromptManager = config["configurable"]["prompt_manager"]

        # D+2: Reset transfer flag here (routing functions must be pure)
        state["transfer_requested"] = False

        # D+1: Increment transfer count on re-entry from another agent
        if state.get("current_agent", "router") != "router":
            state["transfer_count"] = state.get("transfer_count", 0) + 1

        logging.info(
            "Router node: start",
            extra={
                "session_id": session_id,
                "message_count": len(state["messages"]),
                "transfer_count": state.get("transfer_count", 0),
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
            f"Router: context built, summary_length={len(router_context.conversation_summary)}",
            extra={"session_id": session_id},
        )

        system_prompt = prompt_manager.get_system_prompt(
            agent_name="router",
            context=router_context,
        )

        logging.debug(
            f"Router: system prompt rendered, length={len(system_prompt)}",
            extra={"session_id": session_id},
        )

        messages: list[BaseMessage] = [SystemMessage(content=system_prompt)] + state["messages"]

        logging.debug(
            f"Router: invoking LLM, message_count={len(messages)}",
            extra={"session_id": session_id},
        )

        llm_start = time.time()
        response = await router_llm.ainvoke(messages, tool_choice="none")
        llm_elapsed = time.time() - llm_start

        logging.debug(
            f"Router: LLM response received, content_length={len(response.content)}, duration={llm_elapsed:.2f}s",
            extra={"session_id": session_id},
        )

        classification = "unknown"
        confidence = 0.0
        reasoning = ""

        try:
            response_text = response.content.strip()

            if response_text.startswith("```"):
                response_text = response_text.split("\n", 1)[1].rsplit("\n", 1)[0]

            classification_data = json.loads(response_text)

            valid_classifications = ["tech_support", "sales", "project_management"]
            extracted_classification = classification_data.get("classification", "").strip()

            if extracted_classification in valid_classifications:
                classification = extracted_classification
                confidence = 0.95
                reasoning = classification_data.get("reasoning", "")

                logging.info(
                    f'Router: classification={classification}, confidence={confidence:.2f}, reasoning="{reasoning}"',
                    extra={"session_id": session_id},
                )
            else:
                logging.warning(
                    f"Router: invalid classification returned: {extracted_classification}",
                    extra={"session_id": session_id},
                )
                classification = "unknown"
                confidence = 0.0

        except (json.JSONDecodeError, KeyError, AttributeError) as e:
            logging.error(
                f"Router: JSON parse error: {type(e).__name__}: {str(e)}",
                extra={"session_id": session_id},
            )
            classification = "unknown"
            confidence = 0.0

        if confidence < 0.7:
            logging.warning(
                f"Router: low confidence ({confidence:.2f}), overriding to unknown",
                extra={"session_id": session_id},
            )
            classification = "unknown"

        state["classification"] = classification
        state["classification_confidence"] = confidence
        state["current_agent"] = "router"

        elapsed = time.time() - start_time
        logging.info(
            f"Router node: exit, classification={classification}, confidence={confidence:.2f}",
            extra={
                "session_id": session_id,
                "duration_seconds": elapsed,
            },
        )

        return state

    except KeyError as e:
        elapsed = time.time() - start_time
        logging.error(
            f"Router node: config key error: {str(e)}",
            extra={"session_id": session_id, "duration_seconds": elapsed},
        )

        error_msg = "[Router configuration error. Please contact support.]"
        state["messages"].append(AIMessage(content=error_msg))
        state["classification"] = "unknown"
        state["classification_confidence"] = 0.0
        state["current_agent"] = "router"

        return state

    except Exception as e:
        elapsed = time.time() - start_time
        logging.exception(
            f"Router node error: {type(e).__name__}: {str(e)}",
            extra={"session_id": session_id, "duration_seconds": elapsed},
        )

        error_msg = f"[Router Error: {type(e).__name__}. Please try again.]"
        state["messages"].append(AIMessage(content=error_msg))

        state["classification"] = "unknown"
        state["classification_confidence"] = 0.0
        state["current_agent"] = "router"

        return state
