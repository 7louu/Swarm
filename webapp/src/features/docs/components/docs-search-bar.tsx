"use client";

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Search, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { useDocsSearchQuery } from "../queries";
import type { SearchHit } from "../types";

interface DocsSearchBarProps {
  className?: string;
}

export function DocsSearchBar({ className }: DocsSearchBarProps) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const router = useRouter();
  const containerRef = useRef<HTMLDivElement>(null);

  const debouncedQ = useDebounced(q, 250);
  const { data } = useDocsSearchQuery(debouncedQ);
  const hits = data?.hits ?? [];

  useEffect(() => {
    function onMouseDown(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onMouseDown);
    return () => document.removeEventListener("mousedown", onMouseDown);
  }, []);

  function navigateTo(hit: SearchHit) {
    setQ("");
    setOpen(false);
    router.push(`/docs/${hit.slug}`);
  }

  return (
    <div ref={containerRef} className={cn("relative", className)}>
      <div className="relative flex items-center">
        <Search className="absolute left-2.5 h-3.5 w-3.5 text-muted-foreground" />
        <input
          type="search"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          placeholder="Search docs..."
          className={cn(
            "h-8 w-full rounded-md border border-border/60 bg-muted/40 py-1.5 pl-8 pr-8",
            "text-sm outline-none placeholder:text-muted-foreground",
            "focus:border-primary/60 focus:bg-background",
          )}
        />
        {q && (
          <button
            type="button"
            onClick={() => { setQ(""); setOpen(false); }}
            className="absolute right-2.5 text-muted-foreground hover:text-foreground"
            aria-label="Clear search"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}
      </div>

      {open && hits.length > 0 && (
        <ul className="absolute left-0 right-0 top-full z-50 mt-1 max-h-72 overflow-y-auto rounded-md border border-border/60 bg-card shadow-md">
          {hits.map((hit) => (
            <li key={hit.slug}>
              <button
                type="button"
                onClick={() => navigateTo(hit)}
                className="w-full px-3 py-2 text-left hover:bg-accent"
              >
                <p className="text-sm font-medium text-foreground">{hit.title}</p>
                {hit.snippet && (
                  <p className="mt-0.5 line-clamp-1 text-xs text-muted-foreground">
                    {hit.snippet}
                  </p>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function useDebounced<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(t);
  }, [value, delay]);
  return debounced;
}
