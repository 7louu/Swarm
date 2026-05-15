import { cn } from "@/lib/utils";
import type { AgentName } from "@/types";
import { getAgentMeta } from "../lib/agent-meta";

type Size = "xs" | "sm" | "md" | "lg" | "xl";

const SIZES: Record<Size, string> = {
  xs: "h-5 w-5 text-[10px]",
  sm: "h-6 w-6 text-xs",
  md: "h-8 w-8 text-sm",
  lg: "h-10 w-10 text-base",
  xl: "h-14 w-14 text-lg",
};

interface AgentAvatarProps {
  agent: AgentName | null | undefined;
  size?: Size;
  className?: string;
  /** When true, hides the colored ring border (e.g. when the parent already renders one). */
  noBorder?: boolean;
}

export function AgentAvatar({
  agent,
  size = "md",
  className,
  noBorder = false,
}: AgentAvatarProps) {
  const meta = getAgentMeta(agent);
  return (
    <span
      aria-hidden="true"
      className={cn(
        "inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full font-medium",
        !noBorder && "border",
        meta.tokenClass.bgSoft,
        !noBorder && meta.tokenClass.border,
        meta.tokenClass.text,
        SIZES[size],
        className
      )}
    >
      {/* eslint-disable-next-line @next/next/no-img-element -- inline data URI, not a remote asset */}
      <img
        src={meta.avatarUri}
        alt=""
        className="h-full w-full object-cover"
        draggable={false}
      />
    </span>
  );
}
