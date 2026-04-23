"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiResponseError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { PrimaryUseCase, User } from "@/types";

const OPTIONS: { id: PrimaryUseCase; label: string; description: string }[] = [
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
  {
    id: "all",
    label: "All of the above",
    description: "Give me the full multi-agent team.",
  },
];

interface UseCaseFormProps {
  initialValue: PrimaryUseCase | null;
}

export function UseCaseForm({ initialValue }: UseCaseFormProps) {
  const router = useRouter();
  const { refresh } = useAuth();
  const [selected, setSelected] = useState<PrimaryUseCase | null>(initialValue);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) {
      setError("Pick one option to continue.");
      return;
    }
    setError(null);
    setIsSubmitting(true);
    try {
      await api.patch<User>("/api/auth/me", {
        primary_use_case: selected,
      });
      await refresh();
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

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div className="space-y-2 text-center">
        <h1 className="text-2xl font-semibold tracking-tight">
          What brings you here?
        </h1>
        <p className="text-sm text-muted-foreground">
          Pick your primary use case. You can change this later.
        </p>
      </div>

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
          const active = selected === opt.id;
          return (
            <button
              key={opt.id}
              type="button"
              onClick={() => setSelected(opt.id)}
              disabled={isSubmitting}
              className={cn(
                "w-full rounded-md border p-4 text-left transition",
                active
                  ? "border-primary bg-primary/5"
                  : "border-border hover:bg-muted"
              )}
              aria-pressed={active}
            >
              <div className="font-medium">{opt.label}</div>
              <div className="text-sm text-muted-foreground">
                {opt.description}
              </div>
            </button>
          );
        })}
      </div>

      <Button
        type="submit"
        className="w-full"
        disabled={isSubmitting || !selected}
      >
        {isSubmitting ? "Saving..." : "Continue"}
      </Button>
    </form>
  );
}
