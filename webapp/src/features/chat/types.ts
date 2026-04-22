import type { AgentName, ChatHistoryMessage, MessageType } from "@/types";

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
  status: "sent" | "sending" | "failed";
}

/**
 * Inserted between messages when the active agent changes across consecutive
 * assistant messages.
 */
export interface TransferMarker {
  id: string;
  kind: "transfer";
  from: AgentName;
  to: AgentName;
}

export type ChatStreamItem =
  | ({ kind: "message" } & ChatViewMessage)
  | TransferMarker;

export function toViewMessage(
  msg: ChatHistoryMessage,
  index: number
): ChatViewMessage {
  return {
    id: `srv-${msg.timestamp ?? ""}-${index}`,
    type: (msg.type as MessageType) ?? "assistant",
    content: msg.content,
    timestamp: msg.timestamp,
    agent_name: (msg.agent_name as AgentName | null) ?? null,
    status: "sent",
  };
}
