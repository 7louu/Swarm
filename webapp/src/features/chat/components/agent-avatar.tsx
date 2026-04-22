import { cn } from "@/lib/utils";
import type { AgentName } from "@/types";
import { getAgentMeta } from "../lib/agent-meta";

type Size = "xs" | "sm" | "md" | "lg";

const SIZES: Record<Size, string> = {
  xs: "h-5 w-5 text-[10px]",
  sm: "h-6 w-6 text-xs",
  md: "h-8 w-8 text-sm",
  lg: "h-10 w-10 text-base",
};

interface AgentAvatarProps {
  agent: AgentName | null | undefined;
  size?: Size;
  className?: string;
}

export function AgentAvatar({
  agent,
  size = "md",
  className,
}: AgentAvatarProps) {
  const meta = getAgentMeta(agent);
  return (
    <span
      aria-hidden="true"
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-full font-medium",
        meta.tokenClass.bgSoft,
        meta.tokenClass.text,
        SIZES[size],
        className
      )}
    >
      {meta.initial}
    </span>
  );
}
