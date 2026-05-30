"use client";

import type { ReactNode } from "react";
import { RefreshCw } from "lucide-react";
import { DocsSidebar } from "@/features/docs/components/docs-sidebar";
import { DocsSearchBar } from "@/features/docs/components/docs-search-bar";
import { useDocsTreeQuery, useDocsReindexMutation } from "@/features/docs/queries";

export default function DocsLayout({ children }: { children: ReactNode }) {
  const { data: tree = [], isLoading } = useDocsTreeQuery();
  const reindex = useDocsReindexMutation();

  return (
    <div className="flex h-[calc(100vh-5rem)] flex-1 overflow-hidden md:h-[calc(100vh-6rem)]">
      <div className="flex w-60 shrink-0 flex-col border-r border-border/60">
        <div className="flex items-center gap-1 border-b border-border/60 px-3 py-3">
          <DocsSearchBar className="flex-1" />
          <button
            onClick={() => reindex.mutate()}
            disabled={reindex.isPending}
            title="Reload docs from disk"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-foreground disabled:opacity-40"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${reindex.isPending ? "animate-spin" : ""}`} />
          </button>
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
