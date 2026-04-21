import { cn } from "@/lib/utils";
import type { AgentName } from "@/types";
import { getAgentMeta } from "../lib/agent-meta";

interface AgentHandleProps {
  agent: AgentName | null | undefined;
  className?: string;
}

export function AgentHandle({ agent, className }: AgentHandleProps) {
  const meta = getAgentMeta(agent);
  return (
    <span
      className={cn(
        "font-mono text-xs",
        meta.tokenClass.text,
        className
      )}
    >
      {meta.handle}
    </span>
  );
}
