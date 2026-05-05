import { api } from "@/lib/api";
import type {
  CreateLeadRequest,
  Lead,
  LeadListResponse,
  UpdateLeadRequest,
} from "@/types/workspace";

function buildQs(qs: string, after?: string): string {
  const params = new URLSearchParams(qs);
  params.delete("page");
  params.delete("page_size");
  if (after) {
    params.set("after", after);
  }
  const out = params.toString();
  return out ? `?${out}` : "";
}

export const leadsApi = {
  list: (qs: string, after?: string) =>
    api.get<LeadListResponse>(`/api/leads${buildQs(qs, after)}`),
  get: (id: string) => api.get<Lead>(`/api/leads/${encodeURIComponent(id)}`),
  create: (body: CreateLeadRequest) => api.post<Lead>(`/api/leads`, body),
  update: (id: string, body: UpdateLeadRequest) =>
    api.patch<Lead>(`/api/leads/${encodeURIComponent(id)}`, body),
};
