"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { motion, useReducedMotion } from "framer-motion";
import { CheckCircle2 } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiResponseError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { AGENT_META } from "@/features/chat/lib/agent-meta";
import type { AgentName, User } from "@/types";

const AGENTS: AgentName[] = [
  "tech_support",
  "sales",
  "project_manager",
  "marketing",
];

export function DoneClient() {
  const router = useRouter();
  const { refresh } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const hasRun = useRef(false);
  const reducedMotion = useReducedMotion();

  useEffect(() => {
    if (hasRun.current) {
      return;
    }
    hasRun.current = true;

    (async () => {
      try {
        await api.patch<User>("/api/auth/me", {
          onboarding_completed: true,
        });
        await refresh();
        router.replace("/home");
      } catch (err) {
        if (err instanceof ApiResponseError) {
          setError(err.data.detail);
        } else {
          setError("Could not finish onboarding. Please try again.");
        }
      }
    })();
  }, [refresh, router]);

  return (
    <div className="space-y-8 text-center">
      <motion.div
        initial={reducedMotion ? false : { opacity: 0, scale: 0.8 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.4, type: "spring", stiffness: 200, damping: 20 }}
        className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-primary/10"
      >
        <CheckCircle2 className="h-8 w-8 text-primary" aria-hidden="true" />
      </motion.div>

      <motion.div
        initial={reducedMotion ? false : { opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.15, duration: 0.35 }}
        className="space-y-2"
      >
        <h1 className="text-2xl font-semibold tracking-tight">
          Your team is ready
        </h1>
        <p className="text-sm text-muted-foreground">
          {error ?? "Taking you to your workspace..."}
        </p>
      </motion.div>

      <div className="flex justify-center gap-5 sm:gap-8">
        {AGENTS.map((name, idx) => {
          const meta = AGENT_META[name];
          return (
            <motion.div
              key={name}
              initial={reducedMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.3 + idx * 0.06, duration: 0.3 }}
              className="flex flex-col items-center gap-1.5"
            >
              <div
                className="flex h-10 w-10 items-center justify-center rounded-full text-sm font-semibold"
                style={{
                  backgroundColor: `${meta.accentHex}26`,
                  color: meta.accentHex,
                }}
                aria-hidden="true"
              >
                {meta.initial}
              </div>
              <span className="text-xs text-muted-foreground">
                {meta.firstName}
              </span>
            </motion.div>
          );
        })}
      </div>

      {error ? (
        <Button onClick={() => window.location.reload()}>Retry</Button>
      ) : null}
    </div>
  );
}
