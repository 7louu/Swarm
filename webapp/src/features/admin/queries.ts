"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { adminAnalyticsApi, adminAuditApi, adminUsersApi } from "./api";
import type {
  AdminUser,
  AdminUserUpdateRequest,
  AdminUsersListResponse,
  AnalyticsOverview,
  AnalyticsWindow,
  ArtifactsAnalyticsResponse,
  AuditLogListResponse,
  MessagesSeriesResponse,
  ToolsAnalyticsResponse,
} from "./types";

export const adminUsersKeys = {
  all: ["admin", "users"] as const,
  list: (qs: string) => [...adminUsersKeys.all, "list", qs] as const,
};

export function useAdminUsersQuery(qs: string) {
  return useQuery<AdminUsersListResponse>({
    queryKey: adminUsersKeys.list(qs),
    queryFn: () => adminUsersApi.list(qs),
  });
}

export function useUpdateAdminUserMutation(id: string) {
  const qc = useQueryClient();
  return useMutation<AdminUser, Error, AdminUserUpdateRequest>({
    mutationFn: (body) => adminUsersApi.update(id, body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: adminUsersKeys.all });
    },
  });
}

export function useResendAdminVerificationMutation(id: string) {
  return useMutation({
    mutationFn: () => adminUsersApi.resendVerification(id),
  });
}

export function useSoftDeleteAdminUserMutation(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => adminUsersApi.softDelete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: adminUsersKeys.all });
    },
  });
}

export const adminAnalyticsKeys = {
  all: ["admin", "analytics"] as const,
  overview: () => [...adminAnalyticsKeys.all, "overview"] as const,
  messages: (window: AnalyticsWindow) =>
    [...adminAnalyticsKeys.all, "messages", window] as const,
  tools: (window: AnalyticsWindow) =>
    [...adminAnalyticsKeys.all, "tools", window] as const,
  artifacts: () => [...adminAnalyticsKeys.all, "artifacts"] as const,
};

export function useAnalyticsOverviewQuery() {
  return useQuery<AnalyticsOverview>({
    queryKey: adminAnalyticsKeys.overview(),
    queryFn: () => adminAnalyticsApi.overview(),
  });
}

export function useMessagesAnalyticsQuery(window: AnalyticsWindow) {
  return useQuery<MessagesSeriesResponse>({
    queryKey: adminAnalyticsKeys.messages(window),
    queryFn: () => adminAnalyticsApi.messages(window),
  });
}

export function useToolsAnalyticsQuery(window: AnalyticsWindow) {
  return useQuery<ToolsAnalyticsResponse>({
    queryKey: adminAnalyticsKeys.tools(window),
    queryFn: () => adminAnalyticsApi.tools(window),
  });
}

export function useArtifactsAnalyticsQuery() {
  return useQuery<ArtifactsAnalyticsResponse>({
    queryKey: adminAnalyticsKeys.artifacts(),
    queryFn: () => adminAnalyticsApi.artifacts(),
  });
}

export const adminAuditKeys = {
  all: ["admin", "audit-log"] as const,
  list: (qs: string) => [...adminAuditKeys.all, "list", qs] as const,
};

export function useAuditLogQuery(qs: string) {
  return useQuery<AuditLogListResponse>({
    queryKey: adminAuditKeys.list(qs),
    queryFn: () => adminAuditApi.list(qs),
  });
}
