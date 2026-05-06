"use client";

import { useRouter, useSearchParams } from "next/navigation";

import { cn } from "@/lib/utils";

import type { AnalyticsWindow } from "@/features/admin/types";

const OPTIONS: { value: AnalyticsWindow; label: string }[] = [
  { value: "7d", label: "7d" },
  { value: "30d", label: "30d" },
  { value: "90d", label: "90d" },
];

interface WindowToggleProps {
  value: AnalyticsWindow;
}

export function WindowToggle({ value }: WindowToggleProps) {
  const router = useRouter();
  const searchParams = useSearchParams();

  const setWindow = (next: AnalyticsWindow) => {
    const params = new URLSearchParams(searchParams.toString());
    params.set("window", next);
    router.replace(`?${params.toString()}`, { scroll: false });
  };

  return (
    <div
      role="tablist"
      aria-label="Time window"
      className="inline-flex rounded-md border border-border/60 bg-card p-0.5 text-xs"
    >
      {OPTIONS.map((opt) => {
        const active = value === opt.value;
        return (
          <button
            key={opt.value}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => setWindow(opt.value)}
            className={cn(
              "rounded px-3 py-1 font-medium transition-colors",
              active
                ? "bg-muted text-foreground"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}
