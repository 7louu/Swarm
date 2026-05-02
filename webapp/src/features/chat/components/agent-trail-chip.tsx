"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import type { AgentName, TrailEntry } from "@/types";
import { getAgentMeta } from "../lib/agent-meta";

interface AgentTrailChipProps {
  trail: readonly TrailEntry[];
  primaryAgent: AgentName | null;
  className?: string;
}

// Collects the unique non-primary specialists involved in the turn so the
// chip label reads naturally ("with Project Manager" or "with Sales, Project
// Manager"). Supervisor and FINISH entries are filtered out to honour the
// "supervisor invisible" rule.
function collectCollaborators(
  trail: readonly TrailEntry[],
  primary: AgentName | null
): AgentName[] {
  const seen = new Set<AgentName>();
  const out: AgentName[] = [];
  for (const entry of trail) {
    const candidate = entry.to === "FINISH" ? entry.from : entry.to;
    if (!candidate) continue;
    if (candidate === primary) continue;
    if (seen.has(candidate as AgentName)) continue;
    seen.add(candidate as AgentName);
    out.push(candidate as AgentName);
  }
  return out;
}

export function AgentTrailChip({
  trail,
  primaryAgent,
  className,
}: AgentTrailChipProps) {
  const [expanded, setExpanded] = useState(false);

  if (trail.length < 2) return null;

  const collaborators = collectCollaborators(trail, primaryAgent);
  if (collaborators.length === 0) return null;

  const labels = collaborators.map((a) => getAgentMeta(a).label).join(", ");
  const id = `agent-trail-${trail[0]?.ts ?? trail.length}`;

  return (
    <div className={cn("flex flex-col gap-1", className)}>
      <button
        type="button"
        aria-expanded={expanded}
        aria-controls={id}
        onClick={() => setExpanded((v) => !v)}
        className={cn(
          "inline-flex w-fit items-center gap-1.5 rounded-full border border-border bg-muted/50 px-2.5 py-0.5",
          "font-mono text-[11px] text-muted-foreground hover:bg-muted",
          "transition-colors"
        )}
      >
        <span>with {labels}</span>
        <ChevronDown
          className={cn(
            "h-3 w-3 transition-transform",
            expanded && "rotate-180"
          )}
          aria-hidden="true"
        />
      </button>
      <AnimatePresence initial={false}>
        {expanded ? (
          <motion.div
            key={id}
            id={id}
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="overflow-hidden"
          >
            <ol className="flex flex-col gap-1 rounded-md border border-border bg-muted/30 px-3 py-2 text-xs">
              {trail.map((entry, idx) => (
                <TrailLine key={`${entry.hop}-${idx}`} entry={entry} />
              ))}
            </ol>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}

function TrailLine({ entry }: { entry: TrailEntry }) {
  // FINISH is invisible to the user — treat the previous specialist as the
  // closing actor.
  const fromMeta = entry.from ? getAgentMeta(entry.from) : null;
  const toLabel =
    entry.to === "FINISH"
      ? "Wrapped up"
      : getAgentMeta(entry.to as AgentName).label;
  const reason = entry.reason ? entry.reason.replace(/_/g, " ") : "";

  return (
    <li className="flex flex-wrap items-center gap-1.5 text-muted-foreground">
      {fromMeta ? (
        <>
          <span className={cn("font-mono", fromMeta.tokenClass.text)}>
            {fromMeta.handle}
          </span>
          <ArrowRight className="h-3 w-3" aria-hidden="true" />
        </>
      ) : (
        <span className="text-foreground">Started with</span>
      )}
      <span className="text-foreground">{toLabel}</span>
      {reason ? (
        <span className="text-[11px] italic text-muted-foreground/80">
          ({reason})
        </span>
      ) : null}
    </li>
  );
}
