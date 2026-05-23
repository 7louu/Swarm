"use client";

import { Zap } from "lucide-react";
import { cn } from "@/lib/utils";
import type { MetaResponse } from "../types";

interface DocsMetaFooterProps {
  meta: MetaResponse;
  isGenerated: boolean;
  lastUpdated: string | null;
  className?: string;
}

export function DocsMetaFooter({ meta, isGenerated, lastUpdated, className }: DocsMetaFooterProps) {
  const generatedAt = new Date(meta.generated_at).toLocaleString();
  return (
    <footer className={cn("flex flex-wrap items-center gap-3 text-xs text-muted-foreground", className)}>
      {isGenerated && (
        <span className="flex items-center gap-1 rounded-full bg-primary/10 px-2 py-0.5 text-primary">
          <Zap className="h-3 w-3" />
          Auto-generated
        </span>
      )}
      {lastUpdated && !isGenerated && (
        <span>Updated {new Date(lastUpdated).toLocaleDateString()}</span>
      )}
      {isGenerated && (
        <span>As of {generatedAt}</span>
      )}
      <span className="ml-auto">
        {meta.doc_count} sections &middot; v{meta.build_version}
      </span>
    </footer>
  );
}
