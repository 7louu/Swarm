import { cn } from "@/lib/utils";
import { AgentDisabledBadge } from "@/features/studio/agents/components/agent-disabled-badge";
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
  const responder = normalizeAgentName(message.agent_name);
  // For unavailable replies, the bubble represents the *original* agent the
  // user tried to reach, not the unknown_handler that produced the text. This
  // makes the disabled state recognizable at a glance (Tech Support persona,
  // grayed out, Unavailable badge) instead of looking like a generic refusal.
  const disabledAgent = message.disabled_agent ?? null;
  const persona = disabledAgent ?? responder;
  const meta = getAgentMeta(persona);
  const isDisabled = Boolean(disabledAgent);

  return (
    <div className="group flex gap-3">
      <AgentAvatar
        agent={persona}
        size="md"
        className={cn("mt-1", isDisabled && "grayscale")}
      />
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={cn(
              "text-sm font-medium",
              isDisabled ? "text-muted-foreground" : meta.tokenClass.text,
            )}
          >
            {meta.label}
          </span>
          <AgentHandle agent={persona} />
          {isDisabled ? <AgentDisabledBadge size="sm" /> : null}
        </div>
        <div
          className={cn(
            "rounded-2xl rounded-tl-sm px-4 py-3 shadow-sm",
            isDisabled
              ? "border border-dashed border-amber-300/70 bg-amber-50/70 text-amber-950 dark:border-amber-400/40 dark:bg-amber-500/10 dark:text-amber-100"
              : "border border-border bg-card",
          )}
        >
          <MarkdownContent>{message.content}</MarkdownContent>
          {isDisabled ? (
            <p className="mt-2 text-xs text-amber-900/80 dark:text-amber-200/80">
              An administrator has paused this agent. Try a different topic or
              wait until it&rsquo;s re-enabled.
            </p>
          ) : null}
        </div>
        <MessageTimestamp timestamp={message.timestamp} showOnHover className="px-1" />
      </div>
    </div>
  );
}
