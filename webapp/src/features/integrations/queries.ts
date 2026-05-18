"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import {
  integrationsApi,
  type IntegrationListResponse,
} from "./api";

export const integrationKeys = {
  all: ["integrations"] as const,
  list: () => [...integrationKeys.all, "list"] as const,
  detail: (id: string) => [...integrationKeys.all, "detail", id] as const,
};

export function useIntegrationsQuery() {
  return useQuery<IntegrationListResponse>({
    queryKey: integrationKeys.list(),
    queryFn: () => integrationsApi.list(),
  });
}

export function useDisconnectIntegrationMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => integrationsApi.disconnect(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: integrationKeys.all });
    },
  });
}

export function useStartLinkedinAuthMutation() {
  return useMutation({
    mutationFn: (returnTo: string) =>
      integrationsApi.startLinkedinAuth(returnTo),
  });
}

export function useStartHubspotAuthMutation() {
  return useMutation({
    mutationFn: (returnTo: string) =>
      integrationsApi.startHubspotAuth(returnTo),
  });
}

export function useStartAtlassianAuthMutation() {
  return useMutation({
    mutationFn: (returnTo: string) =>
      integrationsApi.startAtlassianAuth(returnTo),
  });
}

export function useStartGoogleCalendarAuthMutation() {
  return useMutation({
    mutationFn: (returnTo: string) =>
      integrationsApi.startGoogleCalendarAuth(returnTo),
  });
}
