"use client";

import { AgentGrid } from "@/features/studio/agents/components/agent-grid";

export default function AgentsStudioPage() {
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-8 p-6 pt-24 md:p-10 md:pt-28">
      <header className="flex flex-col gap-1 animate-in fade-in-0 slide-in-from-bottom-2 duration-300 motion-reduce:animate-none">
        <h1 className="font-heading text-2xl font-semibold tracking-tight md:text-3xl">
          Your AI team
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          Meet your AI team. Tune each agent&apos;s tone and instructions from the
          card below.
        </p>
      </header>
      <AgentGrid />
    </div>
  );
}
