"use client";

import { useEffect, useId, useRef } from "react";

interface MermaidBlockProps {
  code: string;
}

export function MermaidBlock({ code }: MermaidBlockProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const reactId = useId();
  const mermaidId = `mermaid-${reactId.replace(/:/g, "")}`;

  useEffect(() => {
    let cancelled = false;
    async function render() {
      if (!containerRef.current) return;
      const mermaid = (await import("mermaid")).default;
      mermaid.initialize({ startOnLoad: false, theme: "neutral" });
      try {
        const { svg } = await mermaid.render(mermaidId, code);
        if (!cancelled && containerRef.current) {
          containerRef.current.innerHTML = svg;
        }
      } catch {
        if (!cancelled && containerRef.current) {
          containerRef.current.innerHTML =
            `<pre class="text-xs text-destructive">${code}</pre>`;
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
