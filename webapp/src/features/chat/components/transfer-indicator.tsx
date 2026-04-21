import { ArrowRight } from "lucide-react";
import { cn } from "@/lib/utils";
import type { AgentName } from "@/types";
import { getAgentMeta } from "../lib/agent-meta";

interface TransferIndicatorProps {
  from: AgentName;
  to: AgentName;
  className?: string;
}

export function TransferIndicator({
  from,
  to,
  className,
}: TransferIndicatorProps) {
  const fromMeta = getAgentMeta(from);
  const toMeta = getAgentMeta(to);

  return (
    <div
      role="status"
      aria-label={`Conversation transferred from ${fromMeta.label} to ${toMeta.label}`}
      className={cn("flex items-center justify-center py-2", className)}
    >
      <div className="inline-flex items-center gap-2 rounded-full border border-border bg-muted/50 px-3 py-1 text-xs text-muted-foreground">
        <span className="inline-flex items-center gap-1.5">
          <span
            aria-hidden="true"
            className={cn("h-1.5 w-1.5 rounded-full", fromMeta.tokenClass.bg)}
          />
          <span className={cn("font-mono", fromMeta.tokenClass.text)}>
            {fromMeta.handle}
          </span>
        </span>
        <ArrowRight className="h-3 w-3" aria-hidden="true" />
        <span className="inline-flex items-center gap-1.5">
          <span className={cn("font-mono", toMeta.tokenClass.text)}>
            {toMeta.handle}
          </span>
          <span
            aria-hidden="true"
            className={cn("h-1.5 w-1.5 rounded-full", toMeta.tokenClass.bg)}
          />
        </span>
        <span>transferred</span>
      </div>
    </div>
  );
}
