import { api } from "@/lib/api";
import type {
  AdminUser,
  AdminUserUpdateRequest,
  AdminUsersListResponse,
  AnalyticsOverview,
  AnalyticsWindow,
  ArtifactsAnalyticsResponse,
  AuditActionsResponse,
  AuditLogListResponse,
  MessagesSeriesResponse,
  ToolsAnalyticsResponse,
} from "./types";

export const adminUsersApi = {
  list: (qs: string) =>
    api.get<AdminUsersListResponse>(`/api/admin/users${qs ? `?${qs}` : ""}`),
  update: (id: string, body: AdminUserUpdateRequest) =>
    api.patch<AdminUser>(`/api/admin/users/${encodeURIComponent(id)}`, body),
  resendVerification: (id: string) =>
    api.post<{ status: string }>(
      `/api/admin/users/${encodeURIComponent(id)}/resend-verification`,
      {},
    ),
  softDelete: (id: string) =>
    api.delete<{ status: string }>(
      `/api/admin/users/${encodeURIComponent(id)}`,
    ),
  restore: (id: string) =>
    api.post<AdminUser>(
      `/api/admin/users/${encodeURIComponent(id)}/restore`,
      {},
    ),
};

export const adminAnalyticsApi = {
  overview: () => api.get<AnalyticsOverview>("/api/admin/analytics/overview"),
  messages: (window: AnalyticsWindow) =>
    api.get<MessagesSeriesResponse>(
      `/api/admin/analytics/messages?window=${window}`,
    ),
  tools: (window: AnalyticsWindow) =>
    api.get<ToolsAnalyticsResponse>(
      `/api/admin/analytics/tools?window=${window}`,
    ),
  artifacts: () =>
    api.get<ArtifactsAnalyticsResponse>("/api/admin/analytics/artifacts"),
};

export const adminAuditApi = {
  list: (qs: string) =>
    api.get<AuditLogListResponse>(
      `/api/super/audit-log${qs ? `?${qs}` : ""}`,
    ),
  actions: () =>
    api.get<AuditActionsResponse>("/api/super/audit-log/actions"),
};
