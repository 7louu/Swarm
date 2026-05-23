"use client";

import type { ReactNode } from "react";
import { DocsSidebar } from "@/features/docs/components/docs-sidebar";
import { DocsSearchBar } from "@/features/docs/components/docs-search-bar";
import { useDocsTreeQuery } from "@/features/docs/queries";

export default function DocsLayout({ children }: { children: ReactNode }) {
  const { data: tree = [], isLoading } = useDocsTreeQuery();

  return (
    <div className="flex h-[calc(100vh-5rem)] flex-1 overflow-hidden md:h-[calc(100vh-6rem)]">
      <div className="flex w-60 shrink-0 flex-col border-r border-border/60">
        <div className="border-b border-border/60 px-3 py-3">
          <DocsSearchBar className="w-full" />
        </div>
        {isLoading ? (
          <div className="space-y-1 p-3">
            {Array.from({ length: 8 }).map((_, i) => (
              <div key={i} className="h-7 animate-pulse rounded bg-muted" />
            ))}
          </div>
        ) : (
          <DocsSidebar tree={tree} />
        )}
      </div>
      <main className="flex-1 overflow-y-auto px-8 py-8">
        {children}
      </main>
    </div>
  );
}
