"use client";

import { AgentGrid } from "@/features/studio/agents/components/agent-grid";

export default function AgentsStudioPage() {
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-5 py-8 md:px-8">
      <header className="flex flex-col gap-1">
        <h1 className="font-heading text-2xl font-semibold tracking-tight md:text-3xl">
          Your AI team
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          Four specialized agents working in Chat. Read-only for now —
          per-agent tuning comes later.
        </p>
      </header>
      <AgentGrid />
    </div>
  );
}
