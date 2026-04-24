import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

interface AdminPageShellProps {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  children: ReactNode;
  /**
   * When true, removes the default horizontal/vertical body padding so the
   * page can render a full-bleed table or drawer anchor.
   */
  flushBody?: boolean;
}

/**
 * Shared page chrome for /(admin) and /(super) routes.
 *
 * Visually mirrors the workspace header (same typographic rhythm, same
 * hairline border) so administrative views feel continuous with the rest
 * of the app, but without the density toggle since these pages are not
 * list-density-driven.
 */
export function AdminPageShell({
  title,
  subtitle,
  actions,
  children,
  flushBody = false,
}: AdminPageShellProps) {
  return (
    <div className="flex h-full flex-col">
      <div
        className={cn(
          "flex flex-col gap-3 border-b border-border/60",
          "px-5 pt-5 pb-4 md:px-8 md:pt-8",
        )}
      >
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0 space-y-1">
            <h1 className="font-heading text-xl font-semibold tracking-tight md:text-2xl">
              {title}
            </h1>
            {subtitle ? (
              <p className="text-sm text-muted-foreground">{subtitle}</p>
            ) : null}
          </div>
          {actions ? (
            <div className="flex shrink-0 items-center gap-2">{actions}</div>
          ) : null}
        </div>
      </div>
      <div className={cn("flex-1", flushBody ? "" : "px-5 py-6 md:px-8")}>
        {children}
      </div>
    </div>
  );
}

interface AdminPlaceholderProps {
  title: string;
  description: string;
}

/**
 * Lightweight empty-state card used by stub pages awaiting implementation
 * in later Phase F tickets. Keeps nav working and communicates intent.
 */
export function AdminPlaceholder({ title, description }: AdminPlaceholderProps) {
  return (
    <div className="rounded-lg border border-border/60 bg-card p-8 text-center">
      <p className="font-heading text-base font-medium">{title}</p>
      <p className="mt-1 text-sm text-muted-foreground">{description}</p>
    </div>
  );
}
