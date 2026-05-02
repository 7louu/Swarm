"use client";

import type { ReactNode } from "react";
import { Rows3, Rows4 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useDensity } from "@/features/workspace/hooks/use-density";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

interface WorkspaceHeaderProps {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  /**
   * When true, hides the density toggle. Use on views without lists
   * (e.g., the Overview page).
   */
  hideDensityToggle?: boolean;
}

export function WorkspaceHeader({
  title,
  subtitle,
  actions,
  hideDensityToggle = false,
}: WorkspaceHeaderProps) {
  const { density, toggle } = useDensity();
  const Icon = density === "compact" ? Rows4 : Rows3;
  const nextLabel = density === "compact" ? "comfortable" : "compact";

  return (
    <div
      className={cn(
        "flex flex-col gap-3 border-b border-border/60",
        "px-5 pt-5 pb-4 md:px-8 md:pt-8"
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
        <div className="flex shrink-0 items-center gap-2">
          {actions}
          {hideDensityToggle ? null : (
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={toggle}
              aria-label={`Switch to ${nextLabel} density`}
              className="gap-1.5"
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline capitalize">{density}</span>
            </Button>
              </TooltipTrigger>
              <TooltipContent>Switch to {nextLabel} density</TooltipContent>
            </Tooltip>
          )}
        </div>
      </div>
    </div>
  );
}
