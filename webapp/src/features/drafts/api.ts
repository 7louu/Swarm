import { api } from "@/lib/api";
import type {
  ContentDraft,
  ContentDraftListResponse,
} from "@/types/workspace";

export const draftsApi = {
  list: (qs: string) =>
    api.get<ContentDraftListResponse>(
      `/api/content/drafts${qs ? `?${qs}` : ""}`
    ),
  get: (id: string) =>
    api.get<ContentDraft>(`/api/content/drafts/${encodeURIComponent(id)}`),
  approve: (id: string) =>
    api.patch<ContentDraft>(
      `/api/content/drafts/${encodeURIComponent(id)}/approve`
    ),
  reject: (id: string, reason?: string) =>
    api.patch<ContentDraft>(
      `/api/content/drafts/${encodeURIComponent(id)}/reject`,
      reason ? { reason } : undefined
    ),
};
