"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { AGENT_META } from "@/features/chat/lib/agent-meta";
import { AgentDisabledBadge } from "@/features/studio/agents/components/agent-disabled-badge";
import { useAgentAvailability } from "@/features/studio/agents/use-agent-availability";
import type { AgentName, PrimaryUseCase } from "@/types";
import { cn } from "@/lib/utils";
import { HUB_AGENTS } from "../lib/selected-agents";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

const USE_CASE_TO_AGENT: Record<PrimaryUseCase, AgentName | null> = {
  support: "tech_support",
  sales: "sales",
  project_management: "project_manager",
  marketing: "marketing",
  all: null,
};

// Pin selected agents first (preserving their mutual order from HUB_AGENTS),
// then the remaining ones. If nothing is selected, fall back to `primaryUseCase`
// for the single-agent ordering; otherwise keep HUB_AGENTS default.
function orderAgents(
  useCase: PrimaryUseCase | null,
  selected: Set<AgentName>
): AgentName[] {
  if (selected.size > 0) {
    const pinned = HUB_AGENTS.filter((a) => selected.has(a));
    const rest = HUB_AGENTS.filter((a) => !selected.has(a));
    return [...pinned, ...rest];
  }
  if (!useCase) return HUB_AGENTS;
  const preferred = USE_CASE_TO_AGENT[useCase];
  if (!preferred) return HUB_AGENTS;
  return [preferred, ...HUB_AGENTS.filter((a) => a !== preferred)];
}

interface AgentQuickStartGridProps {
  primaryUseCase: PrimaryUseCase | null;
  // Agents the user explicitly selected during onboarding or in preferences.
  // Used to visually highlight (ring, pill, spotlight). Empty set = no
  // specific focus — render the grid plain.
  selectedAgents?: Set<AgentName>;
  // Whether the client has mounted. Selection-derived visuals (which depend on
  // sessionStorage) are gated on this to avoid a hydration mismatch.
  mounted?: boolean;
}

export function AgentQuickStartGrid({
  primaryUseCase,
  selectedAgents,
  mounted = false,
}: AgentQuickStartGridProps) {
  const effectiveSelected =
    mounted && selectedAgents ? selectedAgents : new Set<AgentName>();
  const ordered = orderAgents(primaryUseCase, effectiveSelected);
  const reducedMotion = useReducedMotion();
  const { isDisabled } = useAgentAvailability();

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {ordered.map((agentName, idx) => {
        const meta = AGENT_META[agentName];
        const isSelected = effectiveSelected.has(agentName);
        const disabled = isDisabled(agentName);
        const showSelectedTreatment = isSelected && !disabled;
        return (
          <motion.div
            key={agentName}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.05, duration: 0.25 }}
            className="relative"
          >
            {disabled ? (
              <Tooltip>
                <TooltipTrigger asChild>
                  <div
                aria-disabled="true"
                className={cn(
                  "group relative flex h-full cursor-not-allowed flex-col overflow-hidden rounded-xl border border-dashed bg-muted/30 p-5",
                )}
              >
                <span className="absolute right-3 top-3">
                  <AgentDisabledBadge size="sm" />
                </span>
                <div className="flex items-center gap-3 opacity-60">
                  <span
                    className={cn(
                      "inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white grayscale",
                      meta.tokenClass.bg,
                    )}
                    style={{ backgroundColor: meta.accentHex }}
                    aria-hidden="true"
                  >
                    {meta.initial}
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold leading-tight">
                      {meta.firstName}
                    </p>
                    <p className="truncate text-xs leading-tight text-muted-foreground">
                      {meta.role}
                    </p>
                  </div>
                </div>
                <p className="mt-4 text-xs text-muted-foreground">
                  Paused by an administrator. Conversations are temporarily
                  unavailable.
                </p>
              </div>
                </TooltipTrigger>
                <TooltipContent>{meta.firstName} is currently unavailable</TooltipContent>
              </Tooltip>
            ) : (
            <Link
              href={`/chat?agent=${agentName}`}
              className={cn(
                "group relative flex h-full flex-col overflow-hidden rounded-xl border bg-card p-5 transition-all",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                showSelectedTreatment
                  ? "shadow-md hover:shadow-lg"
                  : "border-border hover:border-primary/40 hover:shadow-md"
              )}
              style={
                showSelectedTreatment
                  ? {
                      borderColor: meta.accentHex,
                      boxShadow: `0 0 0 1px ${meta.accentHex}33`,
                    }
                  : undefined
              }
            >
              {showSelectedTreatment ? (
                <>
                  {/* Radial spotlight pulse behind card content. */}
                  <motion.div
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-0 -z-10"
                    style={{
                      background: `radial-gradient(ellipse at center, ${meta.accentHex}22 0%, transparent 70%)`,
                    }}
                    animate={
                      reducedMotion
                        ? { opacity: 0.5 }
                        : { opacity: [0.35, 0.75, 0.35] }
                    }
                    transition={
                      reducedMotion
                        ? { duration: 0 }
                        : {
                            duration: 3.2,
                            repeat: Infinity,
                            ease: "easeInOut",
                          }
                    }
                  />
                  <span
                    className="absolute right-3 top-3 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-white"
                    style={{ backgroundColor: meta.accentHex }}
                  >
                    Your focus
                  </span>
                </>
              ) : null}

              <div className="flex items-center gap-3">
                <span
                  className={cn(
                    "inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white",
                    meta.tokenClass.bg
                  )}
                  style={{ backgroundColor: meta.accentHex }}
                  aria-hidden="true"
                >
                  {meta.initial}
                </span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold leading-tight">
                    {meta.firstName}
                  </p>
                  <p className="truncate text-xs text-muted-foreground leading-tight">
                    {meta.role}
                  </p>
                </div>
              </div>
              <p className="mt-4 text-sm text-muted-foreground">
                Talk to {meta.firstName} about {meta.label.toLowerCase()}.
              </p>
              <span
                className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-primary group-hover:underline"
                aria-hidden="true"
              >
                Start a chat &rarr;
              </span>
            </Link>
            )}
          </motion.div>
        );
      })}
    </div>
  );
}
