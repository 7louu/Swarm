"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import { useTheme } from "next-themes";
import { Check } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiResponseError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { PrimaryUseCase, User } from "@/types";

type SpecificUseCase = Exclude<PrimaryUseCase, "all">;

const USE_CASES: { id: SpecificUseCase; label: string; description: string }[] = [
  {
    id: "support",
    label: "Support",
    description: "Resolve tickets and help users.",
  },
  {
    id: "sales",
    label: "Sales",
    description: "Qualify leads and close deals.",
  },
  {
    id: "project_management",
    label: "Project management",
    description: "Plan projects and track tasks.",
  },
  {
    id: "marketing",
    label: "Marketing",
    description: "Create content and campaigns.",
  },
];

const ALL_IDS = USE_CASES.map((o) => o.id);

// Shared with the onboarding use-case form so both views stay in sync.
const SELECTION_STORAGE_KEY = "swarm_onboarding_use_cases";

function expandToSet(value: PrimaryUseCase | null): Set<SpecificUseCase> {
  if (!value) return new Set();
  if (value === "all") return new Set(ALL_IDS);
  return new Set([value]);
}

const THEME_OPTIONS = [
  { id: "light", label: "Light" },
  { id: "dark", label: "Dark" },
  { id: "system", label: "System" },
] as const;

// Stable no-op subscriber for useSyncExternalStore; `mounted` never changes
// after the first client render so there is nothing to subscribe to.
function subscribeNoop() {
  return () => {};
}

interface PreferencesFormProps {
  initialUser: User | null;
}

export function PreferencesForm({ initialUser }: PreferencesFormProps) {
  const { user, refresh } = useAuth();
  const { theme, setTheme } = useTheme();

  const seed = initialUser ?? user;
  const [selected, setSelected] = useState<Set<SpecificUseCase>>(() =>
    expandToSet(seed?.primary_use_case ?? null)
  );
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Restore exact checkbox state saved during onboarding or a prior settings
  // save (backend only stores "all" for 2+, so we keep the precise set in
  // sessionStorage). Uses the during-render pattern gated on `hasRestored`.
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

  // Re-sync when the auth user loads or changes.
  const [syncedUserId, setSyncedUserId] = useState<string | null>(
    seed?.id ?? null
  );
  if (user && user.id !== syncedUserId) {
    setSyncedUserId(user.id);
    if (selected.size === 0) {
      setSelected(expandToSet(user.primary_use_case ?? null));
    }
  }

  // Theme toggle hydrates from localStorage on the client, which means the
  // server renders `theme=undefined` and the client renders the real value —
  // mismatch on `aria-pressed` and the active class. Gate theme-dependent
  // rendering on a mount flag sourced via useSyncExternalStore so the initial
  // client render matches the server output without setState-in-effect.
  const mounted = useSyncExternalStore(
    subscribeNoop,
    () => true,
    () => false
  );

  // SSR-fail recovery.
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
    setError(null);
    setSuccess(null);
    if (selected.size === 0) {
      setError("Pick at least one focus to save.");
      return;
    }
    setIsSubmitting(true);
    const toSave: PrimaryUseCase =
      selected.size === 1 ? ([...selected][0] as PrimaryUseCase) : "all";
    try {
      await api.patch<User>("/api/auth/me", { primary_use_case: toSave });
      // Persist precise UI selections so the home page + onboarding restore
      // the exact choices (backend loses specificity when 2+ are chosen).
      sessionStorage.setItem(
        SELECTION_STORAGE_KEY,
        JSON.stringify([...selected])
      );
      await refresh();
      setSuccess("Preferences saved.");
    } catch (err) {
      if (err instanceof ApiResponseError) {
        setError(err.data.detail);
      } else {
        setError("Could not save your preferences. Please try again.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      {error ? (
        <div
          role="alert"
          className="rounded-md bg-destructive/10 p-3 text-sm text-destructive"
        >
          {error}
        </div>
      ) : null}
      {success ? (
        <div
          role="status"
          className="rounded-md bg-emerald-500/10 p-3 text-sm text-emerald-600 dark:text-emerald-400"
        >
          {success}
        </div>
      ) : null}

      <section className="space-y-4 rounded-xl border border-border bg-card p-5">
        <div>
          <h2 className="text-sm font-semibold tracking-tight">Theme</h2>
          <p className="text-xs text-muted-foreground">
            Choose a colour scheme. System matches your OS setting.
          </p>
        </div>
        <div className="grid grid-cols-3 gap-2">
          {THEME_OPTIONS.map((opt) => {
            // Avoid hydration mismatch: `theme` is undefined during SSR and
            // resolves to a real value on the client. Only reflect the active
            // state after mount so the initial client render matches the
            // server output.
            const isActive = mounted && theme === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => setTheme(opt.id)}
                className={cn(
                  "rounded-md border px-3 py-2 text-sm transition",
                  isActive
                    ? "border-primary bg-primary/5 font-medium"
                    : "border-border hover:bg-muted"
                )}
                aria-pressed={isActive}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
      </section>

      <section className="space-y-4 rounded-xl border border-border bg-card p-5">
        <div>
          <h2 className="text-sm font-semibold tracking-tight">Primary focus</h2>
          <p className="text-xs text-muted-foreground">
            Select one or more. Picking a single focus pins that agent first on
            your home hub; selecting multiple shows all agents equally.
          </p>
        </div>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {USE_CASES.map((opt) => {
            const isActive = selected.has(opt.id);
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => toggle(opt.id)}
                disabled={isSubmitting}
                className={cn(
                  "flex items-start gap-3 rounded-md border p-3 text-left transition",
                  isActive
                    ? "border-primary bg-primary/5"
                    : "border-border hover:bg-muted"
                )}
                aria-pressed={isActive}
              >
                <span
                  className={cn(
                    "mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded border transition",
                    isActive
                      ? "border-primary bg-primary"
                      : "border-muted-foreground"
                  )}
                  aria-hidden="true"
                >
                  {isActive ? (
                    <Check
                      className="h-3 w-3 text-primary-foreground"
                      strokeWidth={3}
                    />
                  ) : null}
                </span>
                <span className="flex flex-col gap-1">
                  <span className="text-sm font-medium">{opt.label}</span>
                  <span className="text-xs text-muted-foreground">
                    {opt.description}
                  </span>
                </span>
              </button>
            );
          })}
        </div>
        <button
          type="button"
          onClick={toggleAll}
          disabled={isSubmitting}
          className={cn(
            "flex w-full items-start gap-3 rounded-md border p-3 text-left transition",
            allSelected
              ? "border-primary bg-primary/5"
              : "border-border hover:bg-muted"
          )}
          aria-pressed={allSelected}
        >
          <span
            className={cn(
              "mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center rounded border transition",
              allSelected
                ? "border-primary bg-primary"
                : "border-muted-foreground"
            )}
            aria-hidden="true"
          >
            {allSelected ? (
              <Check
                className="h-3 w-3 text-primary-foreground"
                strokeWidth={3}
              />
            ) : null}
          </span>
          <span className="flex flex-col gap-1">
            <span className="text-sm font-medium">All of the above</span>
            <span className="text-xs text-muted-foreground">
              Give me the full multi-agent team.
            </span>
          </span>
        </button>
      </section>

      <div className="flex justify-end">
        <Button type="submit" disabled={isSubmitting || selected.size === 0}>
          {isSubmitting ? "Saving..." : "Save changes"}
        </Button>
      </div>
    </form>
  );
}
