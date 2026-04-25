"use client";

import { useMemo } from "react";

import type { AgentName } from "@/types";

import { useAgentProfilesQuery } from "./queries";

export interface AgentAvailability {
  // Map of agent name -> enabled. Unknown / not-yet-loaded agents default to
  // `true` so the UI never blocks itself when the request is in flight.
  enabled: Record<string, boolean>;
  isLoading: boolean;
  // Convenience: true if a specific agent is currently disabled by a flag.
  isDisabled: (agent: AgentName | string) => boolean;
}

export function useAgentAvailability(): AgentAvailability {
  const { data, isLoading } = useAgentProfilesQuery();

  return useMemo(() => {
    const enabled: Record<string, boolean> = {};
    if (data) {
      for (const agent of data.agents) {
        enabled[agent.name] = agent.enabled;
      }
    }
    return {
      enabled,
      isLoading,
      isDisabled: (agent) => enabled[agent] === false,
    };
  }, [data, isLoading]);
}
