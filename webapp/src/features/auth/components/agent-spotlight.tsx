"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";
import { AGENT_META } from "@/features/chat/lib/agent-meta";
import type { AgentName } from "@/types";
import { cn } from "@/lib/utils";

// Deterministic order — predictable rotation, easy to reason about in tests
// and screenshots. Same order used in the chat empty state.
const ROTATION: AgentName[] = [
  "router",
  "tech_support",
  "sales",
  "project_manager",
  "marketing",
];

const ROTATION_INTERVAL_MS = 4000;

const VALUE_PROPS: Record<AgentName, string> = {
  router: "Sends each message to the right specialist, instantly.",
  tech_support: "Walks you through fixes step by step, no jargon.",
  sales: "Qualifies leads and drafts follow-ups while you focus.",
  project_manager: "Tracks status, surfaces risk, plans the next sprint.",
  marketing: "Turns ideas into campaigns and crisp on-brand copy.",
  unknown: "",
};

const FACTS: readonly string[] = [
  "Always available",
  "Onboards in 60s",
  "Free to start",
];

interface AgentSpotlightProps {
  className?: string;
}

/**
 * Marketing-grade left panel for the auth split-screen. Cycles through the
 * five agents on a 4s interval (paused on prefers-reduced-motion or when the
 * user manually selects one), and uses each agent's accent color as a soft
 * radial gradient — same visual language as the home-page hero cards.
 */
export function AgentSpotlight({ className }: AgentSpotlightProps) {
  const reducedMotion = useReducedMotion();
  const [activeIndex, setActiveIndex] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (reducedMotion || paused) return;
    const id = window.setInterval(() => {
      setActiveIndex((prev) => (prev + 1) % ROTATION.length);
    }, ROTATION_INTERVAL_MS);
    return () => window.clearInterval(id);
  }, [reducedMotion, paused]);

  const activeAgent = ROTATION[activeIndex];
  const meta = AGENT_META[activeAgent];

  return (
    <aside
      aria-label="Meet the Swarm agents"
      className={cn(
        "relative flex h-full flex-col justify-between overflow-hidden p-10 xl:p-14",
        className,
      )}
    >
      {/* Ambient gradient blobs — same language as the chat empty state. */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10 overflow-hidden"
      >
        <div className="motion-safe:animate-pulse absolute -top-16 left-1/4 h-64 w-64 rounded-full bg-primary/15 blur-3xl" />
        <div className="motion-safe:animate-pulse absolute bottom-10 right-0 h-72 w-72 rounded-full bg-purple-500/10 blur-3xl [animation-delay:1.5s]" />
      </div>

      {/* Agent-tinted radial wash — color follows the active agent. */}
      <motion.div
        aria-hidden="true"
        key={`wash-${activeAgent}`}
        className="pointer-events-none absolute inset-0 -z-10"
        initial={{ opacity: 0 }}
        animate={{ opacity: reducedMotion ? 0.6 : 0.85 }}
        transition={{ duration: 0.8, ease: "easeOut" }}
        style={{
          background: `radial-gradient(circle at 70% 20%, ${meta.accentHex}33 0%, transparent 55%)`,
        }}
      />

      {/* Top: wordmark + tagline */}
      <div className="flex flex-col gap-2">
        <p className="font-heading text-3xl font-semibold tracking-tight">
          Swarm
        </p>
        <p className="max-w-sm text-sm text-muted-foreground">
          Your AI team, one conversation.
        </p>
      </div>

      {/* Middle: avatar row + spotlight card */}
      <div className="flex flex-col gap-8">
        <div className="flex items-center gap-3">
          {ROTATION.map((agent, idx) => {
            const m = AGENT_META[agent];
            const isActive = idx === activeIndex;
            return (
              <button
                key={agent}
                type="button"
                onClick={() => {
                  setActiveIndex(idx);
                  setPaused(true);
                }}
                aria-label={`Show ${m.firstName} - ${m.role}`}
                aria-pressed={isActive}
                className={cn(
                  "flex h-11 w-11 items-center justify-center rounded-full text-sm font-semibold text-white shadow-sm transition-all",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
                  isActive
                    ? "scale-110 ring-2 ring-offset-2 ring-offset-background"
                    : "opacity-50 hover:opacity-100",
                )}
                style={{
                  backgroundColor: m.accentHex,
                  ...(isActive ? { boxShadow: `0 0 0 2px ${m.accentHex}` } : {}),
                }}
              >
                {m.initial}
              </button>
            );
          })}
        </div>

        <motion.div
          key={`spot-${activeAgent}`}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, ease: "easeOut" }}
          className="relative overflow-hidden rounded-2xl border bg-card/70 p-6 backdrop-blur"
          style={{
            borderColor: `${meta.accentHex}55`,
            boxShadow: `0 1px 0 ${meta.accentHex}22, 0 8px 24px -12px ${meta.accentHex}55`,
          }}
        >
          <p
            className="text-xs font-semibold uppercase tracking-wide"
            style={{ color: meta.accentHex }}
          >
            {meta.role}
          </p>
          <p className="mt-1 font-heading text-2xl font-semibold tracking-tight">
            {meta.firstName}
          </p>
          <p className="mt-3 text-sm text-foreground/80">
            {VALUE_PROPS[activeAgent]}
          </p>
        </motion.div>
      </div>

      {/* Bottom: factual chips. No fake metrics. */}
      <ul className="flex flex-wrap items-center gap-2">
        {FACTS.map((fact) => (
          <li
            key={fact}
            className="rounded-full border border-border/60 bg-card/60 px-3 py-1 text-xs text-muted-foreground backdrop-blur"
          >
            {fact}
          </li>
        ))}
      </ul>
    </aside>
  );
}
