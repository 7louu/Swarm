import { cn } from "@/lib/utils";
import type { AgentName } from "@/types";
import { getAgentMeta } from "../lib/agent-meta";
import type { ChatStreamPhase } from "../queries";
import { AgentAvatar } from "./agent-avatar";
import { AgentHandle } from "./agent-handle";

interface AgentContextBarProps {
  agent: AgentName | null;
  title?: string | null;
  phase?: ChatStreamPhase;
  className?: string;
}

function describePhase(
  phase: ChatStreamPhase | undefined,
  agent: AgentName | null,
): string {
  if (!phase || phase.status === "idle" || phase.status === "done") {
    return agent ? "Currently handling this conversation" : "Awaiting first message";
  }
  if (phase.status === "sending") return "Sending your message...";
  if (phase.status === "thinking") return "Drafting reply...";
  if (phase.status === "slow") return "Still working...";
  if (phase.status === "agent_active") {
    const activeMeta = getAgentMeta(phase.agent);
    return `${activeMeta.label} is responding...`;
  }
  if (phase.status === "error") return phase.message || "Something went wrong";
  return "";
}

export function AgentContextBar({
  agent,
  title,
  phase,
  className,
}: AgentContextBarProps) {
  const meta = getAgentMeta(agent);
  const subline = describePhase(phase, agent);
  const isLive =
    phase?.status === "sending" ||
    phase?.status === "thinking" ||
    phase?.status === "agent_active";

  return (
    <div
      className={cn(
        "sticky top-0 z-10 border-b border-border/70 bg-background/85 backdrop-blur supports-backdrop-filter:bg-background/65",
        className,
      )}
    >
      <div className="mx-auto flex w-full max-w-3xl items-center gap-3 px-4 py-3 md:px-6">
        <AgentAvatar agent={agent} size="sm" />
        <div className="flex min-w-0 flex-col">
          <div className="flex min-w-0 items-center gap-2">
            <span className="truncate text-sm font-medium text-foreground">
              {title?.trim() ? title : meta.label}
            </span>
            {title?.trim() ? (
              <span
                className={cn(
                  "shrink-0 text-xs",
                  agent ? meta.tokenClass.text : "text-muted-foreground",
                )}
              >
                {meta.label}
              </span>
            ) : (
              <AgentHandle agent={agent} />
            )}
          </div>
          <div className="flex items-center gap-1.5">
            {isLive ? (
              <span
                aria-hidden="true"
                className={cn(
                  "h-1.5 w-1.5 animate-pulse rounded-full",
                  agent ? meta.tokenClass.bg : "bg-foreground/60",
                )}
              />
            ) : null}
            <span
              className={cn(
                "truncate text-xs",
                phase?.status === "error"
                  ? "text-destructive"
                  : "text-muted-foreground",
              )}
            >
              {subline}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
