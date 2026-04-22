import { cn } from "@/lib/utils";
import type { AgentName } from "@/types";
import { getAgentMeta } from "../lib/agent-meta";
import { AgentAvatar } from "./agent-avatar";

interface TypingIndicatorProps {
  agent?: AgentName | null;
  className?: string;
}

export function TypingIndicator({ agent, className }: TypingIndicatorProps) {
  const meta = getAgentMeta(agent);
  return (
    <div
      className={cn("flex gap-3", className)}
      role="status"
      aria-label={`${meta.label} is typing`}
    >
      <AgentAvatar agent={agent ?? null} size="md" className="mt-1" />
      <div className="flex items-end rounded-2xl rounded-tl-sm border border-border bg-card px-4 py-3">
        <span className="flex gap-1">
          <span
            className={cn("h-1.5 w-1.5 animate-bounce rounded-full", meta.tokenClass.bg)}
            style={{ animationDelay: "0ms" }}
          />
          <span
            className={cn("h-1.5 w-1.5 animate-bounce rounded-full", meta.tokenClass.bg)}
            style={{ animationDelay: "150ms" }}
          />
          <span
            className={cn("h-1.5 w-1.5 animate-bounce rounded-full", meta.tokenClass.bg)}
            style={{ animationDelay: "300ms" }}
          />
        </span>
      </div>
    </div>
  );
}
