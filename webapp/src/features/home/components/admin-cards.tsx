import { cn } from "@/lib/utils";

interface StatCardProps {
  label: string;
  value: string;
  hint?: string;
  tone?: "default" | "success" | "warning" | "danger";
}

const TONE_CLASSES: Record<NonNullable<StatCardProps["tone"]>, string> = {
  default: "text-foreground",
  success: "text-emerald-600 dark:text-emerald-400",
  warning: "text-amber-600 dark:text-amber-400",
  danger: "text-destructive",
};

export function StatCard({ label, value, hint, tone = "default" }: StatCardProps) {
  return (
    <div className="rounded-xl border border-border bg-card p-5">
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
        {label}
      </p>
      <p className={cn("mt-2 text-2xl font-semibold tracking-tight", TONE_CLASSES[tone])}>
        {value}
      </p>
      {hint ? (
        <p className="mt-1 text-xs text-muted-foreground">{hint}</p>
      ) : null}
    </div>
  );
}

// Admin placeholder. Real metrics wire up in L20.
export function TeamOverviewCard() {
  return (
    <section
      aria-labelledby="team-overview-heading"
      className="rounded-xl border border-border bg-card p-5"
    >
      <h2 id="team-overview-heading" className="text-sm font-semibold tracking-tight">
        Team overview
      </h2>
      <p className="mt-1 text-xs text-muted-foreground">
        Aggregated metrics across all users. Detailed analytics land with
        workspace admin pages.
      </p>
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard label="Drafts awaiting approval" value="—" />
        <StatCard label="Active tickets" value="—" />
        <StatCard label="Messages (24h)" value="—" />
      </div>
    </section>
  );
}

// Super-admin placeholder. Real health data wires up alongside L21.
export function PlatformHealthCard() {
  return (
    <section
      aria-labelledby="platform-health-heading"
      className="rounded-xl border border-border bg-card p-5"
    >
      <h2 id="platform-health-heading" className="text-sm font-semibold tracking-tight">
        Platform health
      </h2>
      <p className="mt-1 text-xs text-muted-foreground">
        Infrastructure status. Live checks land with super-admin tooling.
      </p>
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard label="Database" value="—" tone="success" />
        <StatCard label="Redis" value="—" tone="success" />
        <StatCard label="Qdrant" value="—" tone="success" />
      </div>
    </section>
  );
}
