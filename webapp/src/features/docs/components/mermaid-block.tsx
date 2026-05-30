"use client";

import { useEffect, useId, useRef } from "react";

interface MermaidBlockProps {
  code: string;
}

function loadMermaid() {
  return import("mermaid").then((mod) => {
    mod.default.initialize({ startOnLoad: false, theme: "neutral" });
    return mod.default;
  });
}

let mermaidPromise: ReturnType<typeof loadMermaid> | null = null;

function getMermaid() {
  if (!mermaidPromise) {
    mermaidPromise = loadMermaid();
  }
  return mermaidPromise;
}

export function MermaidBlock({ code }: MermaidBlockProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const reactId = useId();
  const mermaidId = `mermaid-${reactId.replace(/:/g, "")}`;

  useEffect(() => {
    let cancelled = false;
    async function render() {
      if (!containerRef.current) return;
      const mermaid = await getMermaid();
      try {
        const { svg } = await mermaid.render(mermaidId, code);
        if (!cancelled && containerRef.current) {
          containerRef.current.innerHTML = svg;
        }
      } catch (err) {
        console.error("[MermaidBlock] render failed:", err);
        if (!cancelled && containerRef.current) {
          const escaped = code
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");
          containerRef.current.innerHTML =
            `<pre class="text-xs text-destructive">${escaped}</pre>`;
        }
      }
    }
    render();
    return () => { cancelled = true; };
  }, [code, mermaidId]);

  return (
    <div
      ref={containerRef}
      className="my-4 overflow-x-auto rounded-md border border-border/60 bg-muted/30 p-4"
      aria-label="Diagram"
    />
  );
}
