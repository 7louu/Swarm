"use client";

import { motion, AnimatePresence } from "framer-motion";
import { Square } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ChatStreamPhase } from "../queries";
import { getAgentMeta } from "../lib/agent-meta";

interface ThinkingStripProps {
  phase: ChatStreamPhase;
  className?: string;
  onCancel?: () => void;
}

/**
 * Live status pill shown above the composer while a chat turn is in flight.
 *
 * Renders nothing for `idle` / `done` phases. Shows neutral "Thinking..."
 * while the supervisor decides (UX 3C: never expose routing/supervisor).
 * Switches to an agent-tinted dot once a specialist takes over.
 *
 * When `onCancel` is provided and the turn is in flight, a Stop button is
 * rendered next to the phase label.
 */
export function ThinkingStrip({ phase, className, onCancel }: ThinkingStripProps) {
  const visible =
    phase.status === "sending" ||
    phase.status === "thinking" ||
    phase.status === "agent_active";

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
          {onCancel ? (
            <button
              type="button"
              onClick={onCancel}
              aria-label="Stop generating"
              title="Stop generating"
              className="ml-1 inline-flex h-5 w-5 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <Square className="h-3 w-3" fill="currentColor" />
            </button>
          ) : null}
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}

function PhaseDot({ phase }: { phase: ChatStreamPhase }) {
  if (phase.status === "agent_active") {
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
  if (phase.status === "thinking") return "Thinking...";
  if (phase.status === "agent_active") {
    const meta = getAgentMeta(phase.agent);
    return `${meta.firstName} is drafting a reply...`;
  }
  return "";
}
