import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

interface AdminPageShellProps {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  children: ReactNode;
  flushBody?: boolean;
}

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


