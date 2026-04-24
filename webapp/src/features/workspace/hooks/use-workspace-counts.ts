"use client";

import { useQuery } from "@tanstack/react-query";

import { draftsApi } from "@/features/drafts/api";
import { eventsApi } from "@/features/events/api";
import { leadsApi } from "@/features/leads/api";
import { projectsApi } from "@/features/projects/api";
import { ticketsApi } from "@/features/tickets/api";

export type WorkspaceSection =
  | "tickets"
  | "leads"
  | "projects"
  | "drafts"
  | "events";

export type WorkspaceCounts = Record<WorkspaceSection, number | null>;

const QS = "page=1&page_size=1";

async function fetchCounts(): Promise<WorkspaceCounts> {
  const [tickets, leads, projects, drafts, events] = await Promise.all([
    ticketsApi.list(QS).catch(() => null),
    leadsApi.list(QS).catch(() => null),
    projectsApi.list(QS).catch(() => null),
    draftsApi.list(QS).catch(() => null),
    eventsApi.list(QS).catch(() => null),
  ]);
  return {
    tickets: tickets?.total ?? null,
    leads: leads?.total ?? null,
    projects: projects?.total ?? null,
    drafts: drafts?.total ?? null,
    events: events?.total ?? null,
  };
}

export function useWorkspaceCounts(enabled: boolean = true) {
  return useQuery<WorkspaceCounts>({
    queryKey: ["workspace", "counts"],
    queryFn: fetchCounts,
    enabled,
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  });
}
