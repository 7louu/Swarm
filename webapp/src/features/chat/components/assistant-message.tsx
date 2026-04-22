import { cn } from "@/lib/utils";
import { getAgentMeta } from "../lib/agent-meta";
import { normalizeAgentName } from "../lib/message-utils";
import type { ChatViewMessage } from "../types";
import { AgentAvatar } from "./agent-avatar";
import { AgentHandle } from "./agent-handle";
import { MarkdownContent } from "./markdown-content";
import { MessageTimestamp } from "./message-timestamp";

interface AssistantMessageProps {
  message: ChatViewMessage;
}

export function AssistantMessage({ message }: AssistantMessageProps) {
  const agent = normalizeAgentName(message.agent_name);
  const meta = getAgentMeta(agent);

  return (
    <div className="group flex gap-3">
      <AgentAvatar agent={agent} size="md" className="mt-1" />
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="flex items-center gap-2">
          <span className={cn("text-sm font-medium", meta.tokenClass.text)}>
            {meta.label}
          </span>
          <AgentHandle agent={agent} />
        </div>
        <div className="rounded-2xl rounded-tl-sm border border-border bg-card px-4 py-3 shadow-sm">
          <MarkdownContent>{message.content}</MarkdownContent>
        </div>
        <MessageTimestamp timestamp={message.timestamp} showOnHover className="px-1" />
      </div>
    </div>
  );
}
