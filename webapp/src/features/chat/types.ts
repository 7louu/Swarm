import type { AgentName, ChatHistoryMessage, MessageType, ToolCallEntry, TrailEntry } from "@/types";
import { normalizeAgentName } from "./lib/message-utils";

/**
 * View-layer message type.
 * Extends the server message with optimistic-update status and a stable
 * client-side id for list reconciliation.
 */
export interface ChatViewMessage {
  id: string;
  type: MessageType;
  content: string;
  timestamp: string | null;
  agent_name: AgentName | null;
  status: "sent" | "sending" | "failed" | "cancelled";
  // Set when the supervisor intercepted a request to a feature-flag-disabled
  // agent. The canonical agent name (e.g. "tech_support") drives a special
  // "unavailable" bubble treatment in AssistantMessage.
  disabled_agent?: AgentName | null;
  // Populated when `status === "failed"` to drive the failed-state bubble.
  errorCode?: string;
  errorMessage?: string;
  // Multi-agent collaboration trail. Live-only (not persisted on history reload).
  // Length 0 or 1 = trivial single-agent turn (no chip rendered).
  // Length >= 2 = collaboration; chip + collapsible panel are rendered.
  trail?: TrailEntry[];
  // Provisional flag: set while tokens are still streaming for this bubble.
  // The view should render `streaming_content` with a blinking cursor and
  // suppress the copy button.
  provisional?: boolean;
  streaming_content?: string;
  tool_calls?: ToolCallEntry[];
}

export function toViewMessage(
  msg: ChatHistoryMessage & { _trail?: TrailEntry[] },
  index: number
): ChatViewMessage {
  return {
    id: msg._client_id ?? `srv-${msg.timestamp ?? ""}-${index}`,
    type: (msg.type as MessageType) ?? "assistant",
    content: msg.content,
    timestamp: msg.timestamp,
    agent_name: normalizeAgentName(msg.agent_name),
    status: msg._status ?? "sent",
    disabled_agent: msg.disabled_agent
      ? normalizeAgentName(msg.disabled_agent)
      : null,
    errorCode: msg._error_code,
    errorMessage: msg._error_message,

    trail: msg._trail ?? msg.trail ?? undefined,
    provisional: msg._provisional,
    streaming_content: msg._streaming_content,
    tool_calls: msg.tool_calls,
  };
}
