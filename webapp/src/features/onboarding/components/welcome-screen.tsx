"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { buttonVariants } from "@/components/ui/button";
import { AGENT_META } from "@/features/chat/lib/agent-meta";
import type { AgentName } from "@/types";

const AGENTS: AgentName[] = [
  "tech_support",
  "sales",
  "project_manager",
  "marketing",
];

export function WelcomeScreen() {
  const reducedMotion = useReducedMotion();

  return (
    <div className="space-y-8 text-center">
      <motion.div
        className="space-y-3"
        initial={reducedMotion ? false : { opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
      >
        <h1 className="text-3xl font-semibold tracking-tight">
          Meet your AI team
        </h1>
        <p className="text-muted-foreground">
          Four specialists, one conversation. Set up your workspace in a few
          quick steps.
        </p>
      </motion.div>

      <div className="flex justify-center gap-5 sm:gap-8">
        {AGENTS.map((name, idx) => {
          const meta = AGENT_META[name];
          return (
            <motion.div
              key={name}
              initial={reducedMotion ? false : { opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.15 + idx * 0.07, duration: 0.3 }}
              className="flex flex-col items-center gap-2"
            >
              <div
                className="flex h-14 w-14 items-center justify-center rounded-full text-lg font-semibold"
                style={{
                  backgroundColor: `${meta.accentHex}26`,
                  color: meta.accentHex,
                }}
                aria-hidden="true"
              >
                {meta.initial}
              </div>
              <span className="text-xs font-medium text-muted-foreground">
                {meta.label}
              </span>
            </motion.div>
          );
        })}
      </div>

      <motion.div
        initial={reducedMotion ? false : { opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.55, duration: 0.3 }}
      >
        <Link href="/profile" className={buttonVariants({ size: "lg" })}>
          Get started
        </Link>
      </motion.div>
    </div>
  );
}
