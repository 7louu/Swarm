"use client";

import { useEffect, useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Check } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiResponseError } from "@/lib/api";
import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { PrimaryUseCase, User } from "@/types";

type SpecificUseCase = Exclude<PrimaryUseCase, "all">;

const OPTIONS: { id: SpecificUseCase; label: string; description: string }[] = [
  {
    id: "support",
    label: "Customer support",
    description: "Answer tickets, escalate issues, and manage a queue.",
  },
  {
    id: "sales",
    label: "Sales & CRM",
    description: "Qualify leads, track deals, and follow up automatically.",
  },
  {
    id: "project_management",
    label: "Project management",
    description: "Plan projects, assign tasks, and keep teams aligned.",
  },
  {
    id: "marketing",
    label: "Marketing",
    description: "Draft content, schedule posts, and grow your brand.",
  },
];

const ALL_IDS = OPTIONS.map((o) => o.id);

function expandToSet(value: PrimaryUseCase | null): Set<SpecificUseCase> {
  if (!value) return new Set();
  if (value === "all") return new Set(ALL_IDS);
  return new Set([value]);
}

interface UseCaseFormProps {
  initialValue: PrimaryUseCase | null;
}

// Key used to persist the exact checkbox selections across back/forward navigation.
// The backend can only store a single PrimaryUseCase value ("all" for 2+ items),
// so we keep the actual Set in sessionStorage to restore the correct UI state.
const SELECTION_STORAGE_KEY = "swarm_onboarding_use_cases";

export function UseCaseForm({ initialValue }: UseCaseFormProps) {
  const router = useRouter();
  const { user, refresh } = useAuth();
  const [selected, setSelected] = useState<Set<SpecificUseCase>>(() =>
    expandToSet(initialValue ?? user?.primary_use_case ?? null)
  );
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Restore the exact checkbox selections saved when the user last clicked
  // Continue. This avoids the lossy "all" expansion that happens when 2+ items
  // were saved to the backend and the user presses Back. Uses the React
  // "during-render sync" pattern (gated on `hasRestored`) to avoid calling
  // setState in an effect.
  const [hasRestored, setHasRestored] = useState(false);
  if (!hasRestored && typeof window !== "undefined") {
    setHasRestored(true);
    const stored = sessionStorage.getItem(SELECTION_STORAGE_KEY);
    if (stored) {
      try {
        const parsed = JSON.parse(stored) as SpecificUseCase[];
        if (Array.isArray(parsed) && parsed.length > 0) {
          setSelected(new Set(parsed));
        }
      } catch {
        // ignore corrupt data
      }
    }
  }

  const [syncedUseCase, setSyncedUseCase] = useState<PrimaryUseCase | null>(
    initialValue ?? user?.primary_use_case ?? null
  );
  const latestUseCase = user?.primary_use_case ?? null;
  if (latestUseCase !== syncedUseCase) {
    setSyncedUseCase(latestUseCase);
    if (selected.size === 0 && latestUseCase) {
      setSelected(expandToSet(latestUseCase));
    }
  }

  // SSR-fail recovery: load user from backend if context is empty.
  useEffect(() => {
    if (!user) void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function toggle(id: SpecificUseCase) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }

  const allSelected = ALL_IDS.every((id) => selected.has(id));

  function toggleAll() {
    setSelected(allSelected ? new Set() : new Set(ALL_IDS));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (selected.size === 0) {
      setError("Pick at least one option to continue.");
      return;
    }
    setError(null);
    setIsSubmitting(true);
    // Multiple selections map to "all" since the backend stores a single value.
    const toSave: PrimaryUseCase =
      selected.size === 1 ? ([...selected][0] as PrimaryUseCase) : "all";
    try {
      await api.patch<User>("/api/auth/me", { primary_use_case: toSave });
      await refresh();
      // Persist the exact UI selections so Back navigation restores them
      // correctly (backend stores "all" for 2+ items, losing specificity).
      sessionStorage.setItem(SELECTION_STORAGE_KEY, JSON.stringify([...selected]));
      router.push("/integrations");
    } catch (err) {
      if (err instanceof ApiResponseError) {
        setError(err.data.detail);
      } else {
        setError("Could not save. Please try again.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  const reducedMotion = useReducedMotion();

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <motion.div
        className="space-y-2 text-center"
        initial={reducedMotion ? false : { opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35 }}
      >
        <h1 className="text-2xl font-semibold tracking-tight">
          What brings you here?
        </h1>
        <p className="text-sm text-muted-foreground">
          Select one or more. Selecting multiple shows all agents equally.
        </p>
      </motion.div>

      {error ? (
        <div
          role="alert"
          className="rounded-md bg-destructive/10 p-3 text-sm text-destructive"
        >
          {error}
        </div>
      ) : null}

      <div className="space-y-2">
        {OPTIONS.map((opt) => {
          const active = selected.has(opt.id);
          return (
            <button
              key={opt.id}
              type="button"
              onClick={() => toggle(opt.id)}
              disabled={isSubmitting}
              className={cn(
                "w-full rounded-md border p-4 text-left transition",
                active ? "border-primary bg-primary/5" : "border-border hover:bg-muted"
              )}
              aria-pressed={active}
            >
              <div className="flex items-center gap-3">
                <span
                  className={cn(
                    "inline-flex h-4 w-4 shrink-0 items-center justify-center rounded border transition",
                    active ? "border-primary bg-primary" : "border-muted-foreground"
                  )}
                  aria-hidden="true"
                >
                  {active ? (
                    <Check className="h-3 w-3 text-primary-foreground" strokeWidth={3} />
                  ) : null}
                </span>
                <span className="font-medium">{opt.label}</span>
              </div>
              <p className="mt-1 pl-7 text-sm text-muted-foreground">
                {opt.description}
              </p>
            </button>
          );
        })}

        <button
          type="button"
          onClick={toggleAll}
          disabled={isSubmitting}
          className={cn(
            "w-full rounded-md border p-4 text-left transition",
            allSelected ? "border-primary bg-primary/5" : "border-border hover:bg-muted"
          )}
          aria-pressed={allSelected}
        >
          <div className="flex items-center gap-3">
            <span
              className={cn(
                "inline-flex h-4 w-4 shrink-0 items-center justify-center rounded border transition",
                allSelected ? "border-primary bg-primary" : "border-muted-foreground"
              )}
              aria-hidden="true"
            >
              {allSelected ? (
                <Check className="h-3 w-3 text-primary-foreground" strokeWidth={3} />
              ) : null}
            </span>
            <span className="font-medium">All of the above</span>
          </div>
          <p className="mt-1 pl-7 text-sm text-muted-foreground">
            Give me the full multi-agent team.
          </p>
        </button>
      </div>

      <div className="flex items-center justify-between gap-4">
        <Link href="/profile" className={buttonVariants({ variant: "ghost" })}>
          Back
        </Link>
        <Button type="submit" disabled={isSubmitting || selected.size === 0}>
          {isSubmitting ? "Saving..." : "Continue"}
        </Button>
      </div>
    </form>
  );
}
