import { cn } from "@/lib/utils";
import type { AgentName } from "@/types";
import { getAgentMeta } from "../lib/agent-meta";
import { AgentAvatar } from "./agent-avatar";
import { AgentHandle } from "./agent-handle";

interface AgentContextBarProps {
  agent: AgentName | null;
  className?: string;
}

export function AgentContextBar({ agent, className }: AgentContextBarProps) {
  const meta = getAgentMeta(agent);
  return (
    <div
      className={cn(
        "border-b border-border bg-background/80 backdrop-blur",
        className
      )}
    >
      <div className="mx-auto flex w-full max-w-3xl items-center gap-3 px-4 py-3 md:px-6">
        <AgentAvatar agent={agent} size="sm" />
        <div className="flex min-w-0 flex-col">
          <div className="flex items-center gap-2">
            <span className={cn("text-sm font-medium", meta.tokenClass.text)}>
              {meta.label}
            </span>
            <AgentHandle agent={agent} />
          </div>
          <span className="text-xs text-muted-foreground">
            {agent ? "Currently handling this conversation" : "Awaiting first message"}
          </span>
        </div>
      </div>
    </div>
  );
}
