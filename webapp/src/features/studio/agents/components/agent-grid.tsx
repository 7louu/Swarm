"use client";

import { Skeleton } from "@/components/ui/skeleton";

import { useAgentProfilesQuery } from "../queries";
import { AgentPersonaCard } from "./agent-persona-card";

export function AgentGrid() {
  const { data, isLoading, isError } = useAgentProfilesQuery();

  if (isLoading) {
    return (
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-2">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-[420px] rounded-xl" />
        ))}
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="rounded-lg border border-destructive/50 bg-destructive/5 p-4 text-sm text-destructive">
        Could not load agent profiles. Please refresh the page.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-2">
      {data.agents.map((profile, index) => (
        <div
          key={profile.name}
          style={{ animationDelay: `${index * 60}ms` }}
          className="flex animate-in fade-in-0 slide-in-from-bottom-2 duration-300 [animation-fill-mode:backwards] motion-reduce:animate-none"
        >
          <AgentPersonaCard profile={profile} />
        </div>
      ))}
    </div>
  );
}
