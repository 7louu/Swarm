"use client";

import { useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, ChevronRight, X } from "lucide-react";
import { cn } from "@/lib/utils";
import type { AgentName, ToolCallEntry, TrailEntry } from "@/types";
import { getAgentMeta } from "../lib/agent-meta";

interface TraceStep {
  key: string;
  label: string;
  agent: AgentName | null;
  kind: "agent" | "tool";
  failed?: boolean;
}

interface ToolCallStripProps {
  trail?: readonly TrailEntry[];
  toolCalls?: readonly ToolCallEntry[];
  className?: string;
}

/**
 * Persistent "trace pill" rendered below a completed assistant message.
 * Mirrors the visual language of `ThinkingTrace` (rounded card, dotted
 * step list) but is fully static: no shimmer, no cancel button, no
 * animation. Surfaces the supervisor's hop trail and the tool calls
 * that ran during the turn so users can reconstruct what happened.
 */
export function ToolCallStrip({ trail, toolCalls, className }: ToolCallStripProps) {
  const [expanded, setExpanded] = useState(false);

  const steps = useMemo<TraceStep[]>(() => buildSteps(trail ?? [], toolCalls ?? []), [trail, toolCalls]);

  if (steps.length === 0) return null;

  const toolCount = (toolCalls ?? []).length;
  const agentCount = steps.filter((s) => s.kind === "agent").length;
  const summary = buildSummary(agentCount, toolCount);

  return (
    <div
      className={cn(
        "mt-2 w-full overflow-hidden rounded-2xl border border-border/60 bg-card/60 px-3.5 py-2 shadow-sm backdrop-blur-sm",
        className,
      )}
    >
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
        className="flex w-full items-center gap-2.5 text-left"
      >
        <span
          className={cn(
            "inline-flex h-5 w-5 items-center justify-center rounded-md text-muted-foreground transition-colors",
            "hover:bg-muted/60",
          )}
        >
          <ChevronRight
            className={cn("h-3.5 w-3.5 transition-transform duration-200", expanded && "rotate-90")}
            aria-hidden="true"
          />
        </span>
        <span className="flex-1 truncate text-xs text-muted-foreground">{summary}</span>
      </button>

      <AnimatePresence initial={false}>
        {expanded ? (
          <motion.ol
            key="trace-steps"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="overflow-hidden"
          >
            <div className="ml-[14px] mt-1.5 flex flex-col gap-1.5 border-l border-border/60 pl-3 pb-1">
              {steps.map((step) => (
                <li key={step.key} className="flex items-center gap-2 text-xs text-muted-foreground/90">
                  <StepIcon step={step} />
                  <span className="truncate">{step.label}</span>
                </li>
              ))}
            </div>
          </motion.ol>
        ) : null}
      </AnimatePresence>
    </div>
  );
}

function buildSummary(agentCount: number, toolCount: number): string {
  const parts: string[] = [];
  if (agentCount > 0) {
    parts.push(`${agentCount} ${agentCount === 1 ? "agent" : "agents"}`);
  }
  if (toolCount > 0) {
    parts.push(`${toolCount} ${toolCount === 1 ? "tool" : "tools"}`);
  }
  if (parts.length === 0) return "Trace";
  return `Used ${parts.join(" + ")}`;
}

function buildSteps(trail: readonly TrailEntry[], toolCalls: readonly ToolCallEntry[]): TraceStep[] {
  const steps: TraceStep[] = [];
  const usedToolIds = new Set<string>();

  for (let i = 0; i < trail.length; i++) {
    const entry = trail[i];
    if ((entry.to as string) === "FINISH" || (entry.to as string) === "END") continue;
    const agent = entry.to as AgentName;
    const meta = getAgentMeta(agent);
    steps.push({
      key: `agent-${entry.hop}-${i}`,
      label: `Worked with ${meta.label}`,
      agent,
      kind: "agent",
    });
    for (const tc of toolCalls) {
      if (usedToolIds.has(tc.call_id)) continue;
      if (tc.agent === agent) {
        usedToolIds.add(tc.call_id);
        steps.push({
          key: `tool-${tc.call_id}`,
          label: tc.display_label,
          agent: null,
          kind: "tool",
          failed: tc.status === "failed",
        });
      }
    }
  }

  for (const tc of toolCalls) {
    if (usedToolIds.has(tc.call_id)) continue;
    steps.push({
      key: `tool-${tc.call_id}`,
      label: tc.display_label,
      agent: null,
      kind: "tool",
      failed: tc.status === "failed",
    });
  }

  return steps;
}

function StepIcon({ step }: { step: TraceStep }) {
  if (step.kind === "tool") {
    if (step.failed) {
      return <X className="h-3 w-3 shrink-0 text-destructive" aria-hidden="true" />;
    }
    return <Check className="h-3 w-3 shrink-0 text-emerald-500" aria-hidden="true" />;
  }
  const meta = step.agent ? getAgentMeta(step.agent) : null;
  return (
    <span
      className={cn(
        "inline-block h-1.5 w-1.5 shrink-0 rounded-full",
        meta ? meta.tokenClass.bg : "bg-foreground/40",
      )}
      aria-hidden="true"
    />
  );
}
