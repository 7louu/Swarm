"use client";

import Link from "next/link";
import { ChevronRight, Home } from "lucide-react";
import { cn } from "@/lib/utils";
import type { BreadcrumbItem } from "../types";

interface DocsBreadcrumbsProps {
  breadcrumbs: BreadcrumbItem[];
  className?: string;
}

export function DocsBreadcrumbs({ breadcrumbs, className }: DocsBreadcrumbsProps) {
  return (
    <nav aria-label="Breadcrumb" className={cn("flex items-center gap-1 text-xs text-muted-foreground", className)}>
      {breadcrumbs.map((crumb, i) => {
        const isLast = i === breadcrumbs.length - 1;
        const href = crumb.slug ? `/docs/${crumb.slug}` : "/docs";
        return (
          <span key={crumb.slug || "root"} className="flex items-center gap-1">
            {i > 0 && <ChevronRight className="h-3 w-3 shrink-0 opacity-40" />}
            {isLast ? (
              <span className="font-medium text-foreground">{crumb.title}</span>
            ) : i === 0 ? (
              <Link href="/docs" className="flex items-center gap-1 hover:text-foreground">
                <Home className="h-3 w-3" />
                <span className="sr-only">{crumb.title}</span>
              </Link>
            ) : (
              <Link href={href} className="hover:text-foreground">
                {crumb.title}
              </Link>
            )}
          </span>
        );
      })}
    </nav>
  );
}
