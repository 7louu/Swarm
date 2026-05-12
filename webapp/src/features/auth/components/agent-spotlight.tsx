"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";
import { Zap, Link2, ShieldCheck } from "lucide-react";
import { AGENT_META } from "@/features/chat/lib/agent-meta";
import type { AgentName } from "@/types";
import { cn } from "@/lib/utils";

const ROTATION: AgentName[] = [
  "tech_support",
  "sales",
  "project_manager",
  "marketing",
];

const ROTATION_INTERVAL_MS = 4000;

const VALUE_PROPS: Record<AgentName, string> = {
  tech_support: "Walks you through fixes step by step, no jargon.",
  sales: "Qualifies leads and drafts follow-ups while you focus.",
  project_manager: "Tracks status, surfaces risk, plans the next sprint.",
  marketing: "Turns ideas into campaigns and crisp on-brand copy.",
};

// One-line features — no descriptions, keeps the bottom zone compact.
const FEATURES = [
  { icon: Zap, label: "Real-time multi-agent collaboration" },
  { icon: Link2, label: "Jira, HubSpot & LinkedIn — connected" },
  { icon: ShieldCheck, label: "Human-in-the-loop controls" },
] as const;

const FACTS = ["Always available", "Onboards in 60s", "Free to start"] as const;

// Conversation preview lives inside the spotlight card so it's always
// contextually anchored to the agent the user just read about.
const PREVIEW_MESSAGES: Record<AgentName, { user: string; agent: string }> = {
  tech_support: {
    user: "Our deployment pipeline keeps failing on step 3.",
    agent: "I checked the logs — it's a missing env var. Here's the fix.",
  },
  sales: {
    user: "Draft a follow-up for the Acme deal after 3 days of silence.",
    agent: "Done. Subject line is punchy, CTA is clear. Want me to send it?",
  },
  project_manager: {
    user: "Create a task: 'Q2 retrospective', high priority.",
    agent: "Task created and assigned to the sprint. I flagged it as at-risk.",
  },
  marketing: {
    user: "Write a LinkedIn post announcing our new integrations.",
    agent: "Here's a draft with three hook variations. Which tone fits best?",
  },
};

interface AgentSpotlightProps {
  className?: string;
}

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
  const preview = PREVIEW_MESSAGES[activeAgent];

  return (
    <aside
      aria-label="Meet the Swarm agents"
      className={cn(
        "relative flex h-full flex-col justify-between overflow-hidden p-10 xl:p-14",
        className,
      )}
    >
      {/* Ambient gradient blobs */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 overflow-hidden"
      >
        <div className="motion-safe:animate-pulse absolute -top-16 left-1/4 h-64 w-64 rounded-full bg-primary/10 blur-3xl" />
        <div className="motion-safe:animate-pulse absolute bottom-10 right-0 h-72 w-72 rounded-full bg-purple-500/8 blur-3xl [animation-delay:1.5s]" />
      </div>

      {/* Agent-tinted radial wash */}
      <motion.div
        aria-hidden="true"
        key={`wash-${activeAgent}`}
        className="pointer-events-none absolute inset-0"
        initial={{ opacity: 0 }}
        animate={{ opacity: reducedMotion ? 0.5 : 0.7 }}
        transition={{ duration: 0.8, ease: "easeOut" }}
        style={{
          background: `radial-gradient(circle at 70% 20%, ${meta.accentHex}28 0%, transparent 55%)`,
        }}
      />

      {/* ── 1. BRAND + FEATURES ─────────────────────────────────── */}
      <div className="flex flex-col gap-10">
        <div className="flex flex-col gap-2">
          <p className="font-heading text-4xl font-bold tracking-tight text-foreground">
            Swarm
          </p>
          <p className="text-base font-semibold text-foreground/85">
            Your AI team, one conversation.
          </p>
        </div>

        {/* ── FEATURES (now near the top, right after brand) ───────── */}
        <div className="flex flex-col gap-3">
          <p className="text-sm font-bold text-foreground">
            What you can do
          </p>
          <ul className="flex flex-col gap-2 max-w-[280px]">
            {FEATURES.map(({ icon: Icon, label }) => (
              <li
                key={label}
                className="flex items-center gap-3 rounded-xl border border-border/50 bg-card/75 px-3 py-2.5 text-sm font-medium text-foreground backdrop-blur-sm"
              >
                <span
                  className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md"
                  style={{ backgroundColor: `${meta.accentHex}22` }}
                >
                  <Icon
                    className="h-3.5 w-3.5"
                    style={{ color: meta.accentHex }}
                    aria-hidden="true"
                  />
                </span>
                {label}
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* ── 2. TEAM + DEMO ─────────────────────────────────────────── */}
      <div className="flex flex-col gap-4">
        <p className="text-sm font-bold text-foreground">
          Your team
        </p>

        {/* Avatar selector */}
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
                aria-label={`Show ${m.firstName} — ${m.role}`}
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

        {/* Spotlight card + conversation preview */}
        <motion.div
          key={`spot-${activeAgent}`}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, ease: "easeOut" }}
          className="rounded-2xl border bg-card/80 p-5 backdrop-blur-sm"
          style={{
            borderColor: `${meta.accentHex}55`,
            boxShadow: `0 1px 0 ${meta.accentHex}22, 0 8px 24px -12px ${meta.accentHex}44`,
          }}
        >
          <p
            className="text-xs font-bold uppercase tracking-wide"
            style={{ color: meta.accentHex }}
          >
            {meta.role}
          </p>
          <p className="mt-0.5 font-heading text-xl font-semibold tracking-tight">
            {meta.firstName}
          </p>
          <p className="mt-2 text-sm text-foreground/75">{VALUE_PROPS[activeAgent]}</p>

          <div className="mt-4 border-t pt-4" style={{ borderColor: `${meta.accentHex}28` }}>
            <p className="mb-3 text-[11px] font-semibold text-muted-foreground">
              Ask {meta.firstName} something like:
            </p>
            <motion.div
              key={`preview-${activeAgent}`}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.2, delay: 0.12 }}
              className="flex flex-col gap-2"
            >
              <div className="flex justify-end">
                <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-primary px-3 py-2 text-xs leading-relaxed text-primary-foreground shadow-sm">
                  {preview.user}
                </div>
              </div>
              <div className="flex items-end gap-2">
                <div
                  className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[9px] font-bold text-white shadow-sm"
                  style={{ backgroundColor: meta.accentHex }}
                  aria-hidden="true"
                >
                  {meta.initial}
                </div>
                <div
                  className="max-w-[85%] rounded-2xl rounded-bl-sm border bg-background/70 px-3 py-2 text-xs leading-relaxed text-foreground shadow-sm"
                  style={{ borderColor: `${meta.accentHex}35` }}
                >
                  {preview.agent}
                </div>
              </div>
            </motion.div>
          </div>
        </motion.div>
      </div>

      {/* ── 3. TRUST CHIPS ─────────────────────────────────────────── */}
      <ul className="flex flex-wrap items-center gap-2">
          {FACTS.map((fact) => (
            <li
              key={fact}
              className="rounded-full border border-border/60 bg-card/60 px-3 py-1 text-xs text-muted-foreground backdrop-blur-sm"
            >
              {fact}
            </li>
          ))}
      </ul>
    </aside>
  );
}
