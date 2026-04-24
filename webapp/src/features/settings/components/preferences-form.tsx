"use client";

import { useEffect, useState } from "react";
import { useTheme } from "next-themes";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiResponseError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { PrimaryUseCase, User } from "@/types";

const USE_CASES: { id: PrimaryUseCase; label: string; description: string }[] = [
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
  {
    id: "all",
    label: "All",
    description: "No single focus — show every agent equally.",
  },
];

const THEME_OPTIONS = [
  { id: "light", label: "Light" },
  { id: "dark", label: "Dark" },
  { id: "system", label: "System" },
] as const;

interface PreferencesFormProps {
  initialUser: User | null;
}

export function PreferencesForm({ initialUser }: PreferencesFormProps) {
  const { user, refresh } = useAuth();
  const { theme, setTheme } = useTheme();

  const seed = initialUser ?? user;
  const [useCase, setUseCase] = useState<PrimaryUseCase | null>(
    seed?.primary_use_case ?? null
  );
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [syncedUserId, setSyncedUserId] = useState<string | null>(
    seed?.id ?? null
  );
  if (user && user.id !== syncedUserId) {
    setSyncedUserId(user.id);
    setUseCase(user.primary_use_case ?? null);
  }

  // SSR-fail recovery.
  useEffect(() => {
    if (!user) void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (!useCase) {
      setError("Pick a primary focus to save.");
      return;
    }
    setIsSubmitting(true);
    try {
      await api.patch<User>("/api/auth/me", { primary_use_case: useCase });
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
            const isActive = theme === opt.id;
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
            Affects which agent appears first on your home hub.
          </p>
        </div>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {USE_CASES.map((opt) => {
            const isActive = useCase === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => setUseCase(opt.id)}
                disabled={isSubmitting}
                className={cn(
                  "flex flex-col items-start gap-1 rounded-md border p-3 text-left transition",
                  isActive
                    ? "border-primary bg-primary/5"
                    : "border-border hover:bg-muted"
                )}
                aria-pressed={isActive}
              >
                <span className="text-sm font-medium">{opt.label}</span>
                <span className="text-xs text-muted-foreground">
                  {opt.description}
                </span>
              </button>
            );
          })}
        </div>
      </section>

      <div className="flex justify-end">
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Saving..." : "Save changes"}
        </Button>
      </div>
    </form>
  );
}
