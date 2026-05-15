"use client";

import { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronRight, Sparkles, Square } from "lucide-react";
import { cn } from "@/lib/utils";
import type { AgentName, ToolCallEntry, TrailEntry } from "@/types";
import { getAgentMeta } from "../lib/agent-meta";
import type { ChatStreamPhase } from "../queries";

interface ThinkingTraceProps {
  phase: ChatStreamPhase;
  trail: readonly TrailEntry[];
  toolCalls: readonly ToolCallEntry[];
  onCancel?: () => void;
  className?: string;
}

interface Step {
  key: string;
  label: string;
  agent: AgentName | null;
  done: boolean;
  failed?: boolean;
}

/**
 * Inline "thinking" panel rendered at the bottom of the message list while
 * a turn is streaming. Mimics the step-by-step thinking trace shown by
 * modern AI chat platforms: a shimmer dot for the active step, completed
 * steps above it with a check, and a compact summary that the user can
 * expand to inspect the agent hop history.
 *
 * Hidden when the phase is idle/done/error/interrupted (HITL prompt takes
 * over in that case). Cancel button is rendered inline so the user can
 * stop generation without leaving the conversation flow.
 */
export function ThinkingTrace({
  phase,
  trail,
  toolCalls,
  onCancel,
  className,
}: ThinkingTraceProps) {
  const [expanded, setExpanded] = useState(false);

  const visible =
    phase.status === "sending" ||
    phase.status === "thinking" ||
    phase.status === "agent_active" ||
    phase.status === "slow";

  const steps = useMemo<Step[]>(() => buildSteps(phase, trail, toolCalls), [phase, trail, toolCalls]);
  const activeStep = steps[steps.length - 1];
  const completedSteps = steps.slice(0, -1);

  if (!visible || !activeStep) return null;

  const activeAgent =
    phase.status === "agent_active" ? phase.agent : null;
  const activeMeta = activeAgent ? getAgentMeta(activeAgent) : null;

  return (
    <motion.div
      key="thinking-trace"
      layout
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: 4 }}
      transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
      className={cn(
        "group/trace relative w-full overflow-hidden rounded-2xl border border-border/60 bg-card/60 px-3.5 py-2.5 shadow-sm backdrop-blur-sm",
        className
      )}
      role="status"
      aria-live="polite"
    >
      {/* Subtle animated gradient sheen on the active row */}
      <span
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10 opacity-60"
      >
        <span
          className={cn(
            "absolute inset-y-0 left-0 w-1/3 animate-[shimmer_2.4s_ease-in-out_infinite] bg-gradient-to-r from-transparent via-foreground/[0.04] to-transparent"
          )}
        />
      </span>

      <div className="flex items-center gap-2.5">
        {/* Toggle / chevron */}
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          disabled={completedSteps.length === 0}
          aria-expanded={expanded}
          aria-label={expanded ? "Collapse thinking trace" : "Expand thinking trace"}
          className={cn(
            "inline-flex h-5 w-5 items-center justify-center rounded-md text-muted-foreground transition-colors",
            "hover:bg-muted/60 disabled:cursor-default disabled:opacity-40 disabled:hover:bg-transparent"
          )}
        >
          <ChevronRight
            className={cn(
              "h-3.5 w-3.5 transition-transform duration-200",
              expanded && "rotate-90"
            )}
            aria-hidden="true"
          />
        </button>

        {/* Active step indicator */}
        <ActiveDot agent={activeAgent} />

        <span className="flex-1 truncate text-sm text-muted-foreground">
          <span
            className={cn(
              "font-medium",
              activeMeta ? activeMeta.tokenClass.text : "text-foreground/80"
            )}
          >
            {activeStep.label}
          </span>
          {completedSteps.length > 0 ? (
            <span className="ml-2 text-[11px] tabular-nums text-muted-foreground/70">
              · step {steps.length}
            </span>
          ) : null}
        </span>

        {onCancel ? (
          <button
            type="button"
            onClick={onCancel}
            aria-label="Stop generating"
            title="Stop generating"
            className="inline-flex h-6 w-6 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Square className="h-3 w-3" fill="currentColor" aria-hidden="true" />
          </button>
        ) : null}
      </div>

      <AnimatePresence initial={false}>
        {expanded && completedSteps.length > 0 ? (
          <motion.ol
            key="trace-steps"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.2, ease: "easeOut" }}
            className="overflow-hidden"
          >
            <div className="ml-[14px] mt-2 flex flex-col gap-1.5 border-l border-border/60 pl-3 pb-1">
              {completedSteps.map((step, i) => (
                <motion.li
                  key={step.key}
                  initial={{ opacity: 0, x: -4 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ duration: 0.18, delay: i * 0.02 }}
                  className="flex items-center gap-2 text-xs text-muted-foreground/90"
                >
                  {step.failed ? (
                    <FailedDot />
                  ) : (
                    <CompletedDot agent={step.agent} />
                  )}
                  <span className="truncate">{step.label}</span>
                </motion.li>
              ))}
            </div>
          </motion.ol>
        ) : null}
      </AnimatePresence>
    </motion.div>
  );
}

function ActiveDot({ agent }: { agent: AgentName | null }) {
  const meta = agent ? getAgentMeta(agent) : null;
  return (
    <span className="relative inline-flex h-5 w-5 items-center justify-center">
      <span
        className={cn(
          "absolute inline-flex h-5 w-5 animate-ping rounded-full opacity-40",
          meta ? meta.tokenClass.bg : "bg-foreground/40"
        )}
      />
      <span
        className={cn(
          "relative inline-flex h-2 w-2 items-center justify-center rounded-full",
          meta ? meta.tokenClass.bg : "bg-foreground/70"
        )}
      >
        {!meta ? (
          <Sparkles
            className="h-2 w-2 text-background"
            aria-hidden="true"
          />
        ) : null}
      </span>
    </span>
  );
}

function CompletedDot({ agent }: { agent: AgentName | null }) {
  const meta = agent ? getAgentMeta(agent) : null;
  return (
    <span
      className={cn(
        "inline-block h-1.5 w-1.5 shrink-0 rounded-full",
        meta ? meta.tokenClass.bg : "bg-foreground/40"
      )}
      aria-hidden="true"
    />
  );
}

function FailedDot() {
  return (
    <span
      className="inline-block h-1.5 w-1.5 shrink-0 rounded-full bg-destructive/70"
      aria-hidden="true"
    />
  );
}

/**
 * Derive an ordered list of steps for the trace. The active step is always
 * the last one. Trail entries are exposed as completed steps; the active
 * phase becomes the trailing in-progress step.
 *
 * Supervisor terminology is never surfaced (UX 3C). Routing decisions are
 * relabeled as "Routing..." until a specialist takes over.
 */
function buildSteps(
  phase: ChatStreamPhase,
  trail: readonly TrailEntry[],
  toolCalls: readonly ToolCallEntry[]
): Step[] {
  const steps: Step[] = [];

  // Always start with the initial "Thinking" step. Subsequent hops replace
  // its meaning once a specialist is selected.
  steps.push({
    key: "step-thinking",
    label: "Thinking",
    agent: null,
    done: false,
  });

  // Completed hops from the supervisor trail. FINISH entries are ignored —
  // they mark the end of the graph and aren't a meaningful user-facing step.
  for (let i = 0; i < trail.length; i++) {
    const entry = trail[i];
    if (entry.to === "FINISH") continue;
    const agent = entry.to as AgentName;
    const meta = getAgentMeta(agent);
    steps.push({
      key: `step-hop-${entry.hop}-${i}`,
      label: `Working with ${meta.label}`,
      agent,
      done: true,
    });
  }

  // Trailing in-progress step derived from the current phase.
  if (phase.status === "sending") {
    // Just queued — keep initial Thinking step as the active one.
  } else if (phase.status === "thinking") {
    // Same — keep "Thinking" but mark earlier steps as done.
  } else if (phase.status === "agent_active") {
    // Inject completed/pending tool call sub-steps before the active agent step.
    for (const tc of toolCalls) {
      if (tc.status === "pending") {
        steps.push({
          key: `tool-${tc.call_id}`,
          label: tc.display_label,
          agent: null,
          done: false,
        });
      } else {
        steps.push({
          key: `tool-${tc.call_id}`,
          label: tc.display_label,
          agent: null,
          done: true,
          failed: tc.status === "failed",
        });
      }
    }
    const meta = phase.agent ? getAgentMeta(phase.agent) : null;
    steps.push({
      key: `step-active-${phase.agent ?? "unknown"}`,
      label: meta ? `${meta.firstName} is drafting a reply` : "Drafting a reply",
      agent: phase.agent ?? null,
      done: false,
    });
  }

  // Mark all but the last step as done.
  for (let i = 0; i < steps.length - 1; i++) steps[i].done = true;

  return steps;
}
