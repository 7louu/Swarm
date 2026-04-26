"use client";

import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";
import type { ChatStreamPhase } from "../queries";
import { getAgentMeta } from "../lib/agent-meta";

interface ThinkingStripProps {
  phase: ChatStreamPhase;
  className?: string;
}

/**
 * Live status pill shown above the composer while a chat turn is in flight.
 *
 * Renders nothing for `idle` / `done` phases. For `routing` and `thinking`
 * states it shows an agent-tinted dot, a human label, and a soft pulse — so
 * the user sees that the system is alive instead of staring at a frozen UI.
 */
export function ThinkingStrip({ phase, className }: ThinkingStripProps) {
  const visible =
    phase.status === "sending" ||
    phase.status === "routing" ||
    phase.status === "thinking";

  return (
    <AnimatePresence initial={false}>
      {visible ? (
        <motion.div
          key="thinking-strip"
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: 4 }}
          transition={{ duration: 0.18, ease: "easeOut" }}
          className={cn(
            "mx-auto flex w-fit items-center gap-2 rounded-full border border-border/70 bg-card/70 px-3 py-1 text-xs text-muted-foreground shadow-sm backdrop-blur",
            className
          )}
          role="status"
          aria-live="polite"
        >
          <PhaseDot phase={phase} />
          <span className="font-medium tracking-wide">{phaseLabel(phase)}</span>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}

function PhaseDot({ phase }: { phase: ChatStreamPhase }) {
  if (phase.status === "thinking") {
    const meta = getAgentMeta(phase.agent);
    return (
      <span
        className={cn(
          "h-2 w-2 animate-pulse rounded-full",
          meta.tokenClass.bg
        )}
      />
    );
  }
  return <span className="h-2 w-2 animate-pulse rounded-full bg-foreground/60" />;
}

function phaseLabel(phase: ChatStreamPhase): string {
  if (phase.status === "sending") return "Sending...";
  if (phase.status === "routing") return "Routing your request...";
  if (phase.status === "thinking") {
    const meta = getAgentMeta(phase.agent);
    return `${meta.firstName} is drafting a reply...`;
  }
  return "";
}
