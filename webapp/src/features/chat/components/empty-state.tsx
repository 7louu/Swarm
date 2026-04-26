"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { cn } from "@/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { AGENT_META } from "../lib/agent-meta";
import type { AgentName, PrimaryUseCase } from "@/types";
import { SuggestionChip } from "./suggestion-chip";

interface Suggestion {
  label: string;
  description?: string;
  prompt: string;
}

const DEFAULT_SUGGESTIONS: readonly Suggestion[] = [
  {
    label: "Brief me on a project",
    description: "Status, risks, next steps",
    prompt: "Give me a status briefing on our active projects.",
  },
  {
    label: "Draft marketing copy",
    description: "A short social post",
    prompt: "Draft a short social post announcing a new feature.",
  },
  {
    label: "Technical deep-dive",
    description: "Ask a support question",
    prompt: "Walk me through how our authentication flow works.",
  },
  {
    label: "Qualify a lead",
    description: "Sales conversation",
    prompt: "Help me qualify a lead I just received.",
  },
];

const SUGGESTIONS_BY_USE_CASE: Record<PrimaryUseCase, readonly Suggestion[]> = {
  support: [
    {
      label: "Triage an incident",
      description: "Walk through a customer issue",
      prompt: "A customer reports their dashboard won't load. Help me triage.",
    },
    {
      label: "Draft a status update",
      description: "Customer-facing",
      prompt: "Draft a status update for an ongoing incident in plain English.",
    },
    {
      label: "Explain an error",
      description: "Make it user-friendly",
      prompt: "Translate this error trace into something I can send a customer.",
    },
  ],
  sales: [
    {
      label: "Qualify a lead",
      description: "Discovery questions",
      prompt: "Help me qualify a lead I just received from a webinar.",
    },
    {
      label: "Draft a follow-up email",
      description: "After a demo",
      prompt: "Draft a follow-up email after a product demo with a mid-market prospect.",
    },
    {
      label: "Handle an objection",
      description: '"It is too expensive"',
      prompt: 'Customer says "your pricing is too high". How should I respond?',
    },
  ],
  project_management: [
    {
      label: "Brief me on a project",
      description: "Status, risks, next steps",
      prompt: "Give me a status briefing on our active projects.",
    },
    {
      label: "Plan a sprint",
      description: "Two-week cycle",
      prompt: "Help me plan a two-week sprint with these tickets in mind.",
    },
    {
      label: "Spot risks",
      description: "On a deliverable",
      prompt: "What risks should I be watching on the upcoming launch?",
    },
  ],
  marketing: [
    {
      label: "Draft marketing copy",
      description: "A short social post",
      prompt: "Draft a short social post announcing a new feature.",
    },
    {
      label: "Brainstorm campaigns",
      description: "Quarterly themes",
      prompt: "Brainstorm three campaign themes for next quarter.",
    },
    {
      label: "Refresh a landing page",
      description: "Improve hero copy",
      prompt: "Help me refresh the hero copy on a SaaS landing page.",
    },
  ],
  all: DEFAULT_SUGGESTIONS,
};

function getSuggestions(useCase: PrimaryUseCase | null): readonly Suggestion[] {
  if (!useCase) return DEFAULT_SUGGESTIONS;
  return SUGGESTIONS_BY_USE_CASE[useCase] ?? DEFAULT_SUGGESTIONS;
}

const AGENT_ORDER: AgentName[] = [
  "router",
  "tech_support",
  "sales",
  "project_manager",
  "marketing",
];

interface EmptyStateProps {
  onSelectPrompt: (prompt: string) => void;
  className?: string;
}

export function EmptyState({ onSelectPrompt, className }: EmptyStateProps) {
  const [hoveredAgent, setHoveredAgent] = useState<AgentName | null>(null);
  const { user } = useAuth();
  const suggestions = getSuggestions(user?.primary_use_case ?? null);

  return (
    <div
      className={cn(
        "relative mx-auto flex w-full max-w-2xl flex-col items-center gap-10 px-4 py-12 text-center",
        className
      )}
    >
      {/*
        Ambient gradient blobs. `motion-safe:` ensures they only animate when
        the user has not requested reduced motion.
      */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10 overflow-hidden"
      >
        <div className="motion-safe:animate-pulse absolute -top-10 left-1/4 h-48 w-48 rounded-full bg-primary/10 blur-3xl" />
        <div className="motion-safe:animate-pulse absolute bottom-0 right-1/4 h-56 w-56 rounded-full bg-purple-500/10 blur-3xl [animation-delay:1.5s]" />
      </div>

      {/* Wordmark + tagline */}
      <motion.div
        className="flex flex-col items-center gap-2"
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35, ease: "easeOut" }}
      >
        <h1 className="font-heading text-3xl font-semibold tracking-tight md:text-4xl">
          Swarm
        </h1>
        <p className="max-w-sm text-sm text-muted-foreground md:text-base">
          Your AI team, one conversation.
        </p>
      </motion.div>

      {/* Agent avatar row */}
      <div className="flex w-full items-center justify-center gap-5 sm:gap-8">
        {AGENT_ORDER.map((agentName, index) => {
          const meta = AGENT_META[agentName];
          const isHovered = hoveredAgent === agentName;

          return (
            <motion.div
              key={agentName}
              className="relative flex flex-col items-center"
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{
                delay: 0.1 + index * 0.08,
                duration: 0.35,
                ease: "easeOut",
              }}
              onMouseEnter={() => setHoveredAgent(agentName)}
              onMouseLeave={() => setHoveredAgent(null)}
            >
              {/* Tooltip */}
              <AnimatePresence>
                {isHovered && (
                  <motion.div
                    initial={{ opacity: 0, y: 6, scale: 0.92 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 6, scale: 0.92 }}
                    transition={{ duration: 0.14, ease: "easeOut" }}
                    className="absolute bottom-full mb-3 left-1/2 -translate-x-1/2 z-20 pointer-events-none"
                  >
                    <div className="relative whitespace-nowrap rounded-lg bg-[#1A1A1E] px-3 py-2 text-center shadow-lg ring-1 ring-white/10">
                      <p className="text-xs font-semibold leading-tight text-white">
                        {meta.firstName}{" "}
                        <span className="font-normal text-white/60">
                          is
                        </span>
                      </p>
                      <p className="text-xs font-medium leading-tight" style={{ color: meta.accentHex }}>
                        {meta.role}
                      </p>
                      {/* Down arrow */}
                      <span
                        aria-hidden="true"
                        className="absolute top-full left-1/2 -translate-x-1/2 h-0 w-0 border-x-[5px] border-t-[6px] border-x-transparent border-t-[#1A1A1E]"
                      />
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>

              {/* Avatar */}
              <motion.div
                animate={{ scale: isHovered ? 1.15 : 1 }}
                transition={{ duration: 0.15, ease: "easeOut" }}
                className={cn(
                  "flex h-12 w-12 items-center justify-center rounded-full",
                  "text-base font-semibold cursor-default select-none",
                  "ring-2 ring-offset-2 ring-offset-background",
                  meta.tokenClass.bgSoft,
                  meta.tokenClass.text,
                  meta.tokenClass.border
                )}
              >
                {meta.initial}
              </motion.div>
            </motion.div>
          );
        })}
      </div>

      {/* Suggestion chips */}
      <motion.div
        className="grid w-full grid-cols-1 gap-3 sm:grid-cols-2"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.55, duration: 0.3 }}
      >
        {suggestions.map((s) => (
          <SuggestionChip
            key={s.label}
            label={s.label}
            description={s.description}
            onClick={() => onSelectPrompt(s.prompt)}
          />
        ))}
      </motion.div>
    </div>
  );
}

