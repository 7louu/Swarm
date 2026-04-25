"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { Sparkles } from "lucide-react";
import { AGENT_META } from "@/features/chat/lib/agent-meta";
import { useAgentAvailability } from "@/features/studio/agents/use-agent-availability";
import type { AgentName } from "@/types";
import { cn } from "@/lib/utils";

interface AgentHeroSectionProps {
  // Agents to feature. Render nothing when empty.
  agents: AgentName[];
}

// Featured "For you" hero row surfaced above the main grid when the user has
// explicitly selected 1-3 hub agents. Each hero card uses the agent's accent
// color as a subtle radial gradient, a prominent avatar, a "Recommended for
// you" pill, and a primary CTA linking straight into chat with the agent.
export function AgentHeroSection({ agents }: AgentHeroSectionProps) {
  const reducedMotion = useReducedMotion();
  const { isDisabled } = useAgentAvailability();

  // Hide disabled agents from the "For you" hero entirely — we don't want to
  // recommend something the user can't actually use right now. The full grid
  // below still surfaces their disabled state.
  const visible = agents.filter((a) => !isDisabled(a));
  if (visible.length === 0) return null;

  const gridCols =
    visible.length === 1
      ? "grid-cols-1"
      : visible.length === 2
      ? "grid-cols-1 md:grid-cols-2"
      : "grid-cols-1 md:grid-cols-3";

  return (
    <section aria-labelledby="for-you-heading" className="space-y-3">
      <div className="flex items-center gap-2">
        <Sparkles className="h-4 w-4 text-primary" aria-hidden="true" />
        <h2
          id="for-you-heading"
          className="text-sm font-semibold tracking-tight"
        >
          For you
        </h2>
      </div>
      <div className={cn("grid gap-4", gridCols)}>
        {visible.map((agentName, idx) => {
          const meta = AGENT_META[agentName];
          return (
            <motion.div
              key={agentName}
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.05, duration: 0.3 }}
              className="relative"
            >
              <Link
                href={`/chat?agent=${agentName}`}
                className={cn(
                  "group relative flex h-full flex-col overflow-hidden rounded-2xl border bg-card p-6",
                  "transition-all hover:shadow-xl",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                )}
                style={{
                  borderColor: `${meta.accentHex}66`,
                  boxShadow: `0 1px 0 ${meta.accentHex}22, 0 8px 24px -12px ${meta.accentHex}55`,
                }}
              >
                {/* Accent gradient backdrop. */}
                <motion.div
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-0 -z-10"
                  style={{
                    background: `radial-gradient(circle at 80% 0%, ${meta.accentHex}33 0%, transparent 55%)`,
                  }}
                  animate={
                    reducedMotion
                      ? { opacity: 1 }
                      : { opacity: [0.85, 1, 0.85] }
                  }
                  transition={
                    reducedMotion
                      ? { duration: 0 }
                      : {
                          duration: 4,
                          repeat: Infinity,
                          ease: "easeInOut",
                        }
                  }
                />
                <span
                  className="absolute right-4 top-4 inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-white"
                  style={{ backgroundColor: meta.accentHex }}
                >
                  <Sparkles className="h-3 w-3" aria-hidden="true" />
                  Recommended
                </span>

                <div className="flex items-center gap-4">
                  <span
                    className="inline-flex h-14 w-14 shrink-0 items-center justify-center rounded-full text-lg font-semibold text-white"
                    style={{ backgroundColor: meta.accentHex }}
                    aria-hidden="true"
                  >
                    {meta.initial}
                  </span>
                  <div className="min-w-0">
                    <p className="font-heading text-lg font-semibold leading-tight">
                      {meta.firstName}
                    </p>
                    <p
                      className="text-xs font-medium uppercase tracking-wide"
                      style={{ color: meta.accentHex }}
                    >
                      {meta.role}
                    </p>
                  </div>
                </div>

                <p className="mt-5 text-sm text-muted-foreground">
                  Jump back in with {meta.firstName} to work on{" "}
                  {meta.label.toLowerCase()}.
                </p>

                <span
                  className="mt-6 inline-flex w-fit items-center gap-1.5 rounded-full px-4 py-2 text-sm font-semibold text-white shadow-sm transition-transform group-hover:translate-x-0.5"
                  style={{ backgroundColor: meta.accentHex }}
                >
                  Start a chat &rarr;
                </span>
              </Link>
            </motion.div>
          );
        })}
      </div>
    </section>
  );
}
