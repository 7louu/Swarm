"use client";

import { useQuery } from "@tanstack/react-query";

import { draftsApi } from "@/features/drafts/api";
import { eventsApi } from "@/features/events/api";

export type WorkspaceSection =
  | "tickets"
  | "leads"
  | "projects"
  | "drafts"
  | "events";

export type WorkspaceCounts = Record<WorkspaceSection, number | null>;

const QS = "page=1&page_size=1";

async function fetchCounts(): Promise<WorkspaceCounts> {
  const [drafts, events] = await Promise.all([
    draftsApi.list(QS).catch(() => null),
    eventsApi.list(QS).catch(() => null),
  ]);
  return {
    tickets: null,
    leads: null,
    projects: null,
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
