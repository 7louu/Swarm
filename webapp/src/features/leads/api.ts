import { api } from "@/lib/api";
import type {
  Lead,
  LeadListResponse,
  UpdateLeadRequest,
} from "@/types/workspace";

export const leadsApi = {
  list: (qs: string) =>
    api.get<LeadListResponse>(`/api/leads${qs ? `?${qs}` : ""}`),
  get: (id: string) => api.get<Lead>(`/api/leads/${encodeURIComponent(id)}`),
  update: (id: string, body: UpdateLeadRequest) =>
    api.patch<Lead>(`/api/leads/${encodeURIComponent(id)}`, body),
};
