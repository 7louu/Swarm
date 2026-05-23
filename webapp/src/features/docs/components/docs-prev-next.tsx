"use client";

import Link from "next/link";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import type { NeighborNodes } from "../types";

interface DocsPrevNextProps {
  neighbors: NeighborNodes;
  className?: string;
}

export function DocsPrevNext({ neighbors, className }: DocsPrevNextProps) {
  const { prev, next } = neighbors;
  if (!prev && !next) return null;

  return (
    <div className={cn("flex items-center justify-between gap-4 border-t border-border/60 pt-6", className)}>
      {prev ? (
        <Link
          href={`/docs/${prev.slug}`}
          className="group flex flex-col gap-0.5 rounded-lg border border-border/60 px-4 py-3 transition-colors hover:border-primary/40 hover:bg-accent/40"
        >
          <span className="flex items-center gap-1 text-xs text-muted-foreground">
            <ChevronLeft className="h-3 w-3" />
            Previous
          </span>
          <span className="text-sm font-medium group-hover:text-primary">{prev.title}</span>
        </Link>
      ) : (
        <div />
      )}
      {next ? (
        <Link
          href={`/docs/${next.slug}`}
          className="group flex flex-col items-end gap-0.5 rounded-lg border border-border/60 px-4 py-3 transition-colors hover:border-primary/40 hover:bg-accent/40"
        >
          <span className="flex items-center gap-1 text-xs text-muted-foreground">
            Next
            <ChevronRight className="h-3 w-3" />
          </span>
          <span className="text-sm font-medium group-hover:text-primary">{next.title}</span>
        </Link>
      ) : (
        <div />
      )}
    </div>
  );
}
