import { AGENT_META } from "@/features/chat/lib/agent-meta";
import { AgentAvatar } from "@/features/chat/components/agent-avatar";
import type { AgentName } from "@/types";
import { cn } from "@/lib/utils";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

const ORDER: AgentName[] = [
  "tech_support",
  "sales",
  "project_manager",
  "marketing",
];

interface AgentRibbonProps {
  className?: string;
}

/**
 * Compact mobile fallback for the auth split-screen. When the AgentSpotlight
 * panel is hidden (sub-lg viewports), this row keeps the agent personality
 * visible above the form.
 */
export function AgentRibbon({ className }: AgentRibbonProps) {
  return (
    <div className={cn("flex items-center justify-center gap-2", className)}>
      {ORDER.map((agent) => {
        const m = AGENT_META[agent];
        return (
          <Tooltip key={agent}>
            <TooltipTrigger asChild>
              <span>
                <AgentAvatar agent={agent} size="sm" />
              </span>
            </TooltipTrigger>
            <TooltipContent>{m.firstName} — {m.role}</TooltipContent>
          </Tooltip>
        );
      })}
    </div>
  );
}
