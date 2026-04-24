"use client";

import { useQuery } from "@tanstack/react-query";

import { agentsApi, type AgentProfileListResponse } from "./api";

export const agentProfileKeys = {
  all: ["agent-profiles"] as const,
};

export function useAgentProfilesQuery() {
  return useQuery<AgentProfileListResponse>({
    queryKey: agentProfileKeys.all,
    queryFn: () => agentsApi.listProfiles(),
    staleTime: 5 * 60 * 1000,
  });
}
