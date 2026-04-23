"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import { AGENT_META } from "@/features/chat/lib/agent-meta";
import type { AgentName, PrimaryUseCase } from "@/types";
import { cn } from "@/lib/utils";

// Agents exposed on the home hub. `router` is internal and not surfaced.
const HUB_AGENTS: AgentName[] = [
  "tech_support",
  "sales",
  "project_manager",
  "marketing",
];

const USE_CASE_TO_AGENT: Record<PrimaryUseCase, AgentName | null> = {
  support: "tech_support",
  sales: "sales",
  project_management: "project_manager",
  marketing: "marketing",
  all: null,
};

function orderAgents(useCase: PrimaryUseCase | null): AgentName[] {
  if (!useCase) return HUB_AGENTS;
  const preferred = USE_CASE_TO_AGENT[useCase];
  if (!preferred) return HUB_AGENTS;
  return [preferred, ...HUB_AGENTS.filter((a) => a !== preferred)];
}

interface AgentQuickStartGridProps {
  primaryUseCase: PrimaryUseCase | null;
}

export function AgentQuickStartGrid({ primaryUseCase }: AgentQuickStartGridProps) {
  const ordered = orderAgents(primaryUseCase);
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {ordered.map((agentName, idx) => {
        const meta = AGENT_META[agentName];
        return (
          <motion.div
            key={agentName}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.05, duration: 0.25 }}
          >
            <Link
              href={`/chat?agent=${agentName}`}
              className={cn(
                "group flex h-full flex-col rounded-xl border border-border bg-card p-5 transition-all",
                "hover:border-primary/40 hover:shadow-md focus-visible:outline-none",
                "focus-visible:ring-2 focus-visible:ring-ring"
              )}
            >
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
          </motion.div>
        );
      })}
    </div>
  );
}
