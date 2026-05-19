import type { AgentName, ChatHistoryMessage, MessageType, ToolCallEntry, TrailEntry } from "@/types";
import { normalizeAgentName } from "./lib/message-utils";

export interface ChatViewMessage {
  id: string;
  type: MessageType;
  content: string;
  timestamp: string | null;
  agent_name: AgentName | null;
  status: "sent" | "sending" | "failed" | "cancelled";
  disabled_agent?: AgentName | null;
  errorCode?: string;
  errorMessage?: string;
  trail?: TrailEntry[];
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
