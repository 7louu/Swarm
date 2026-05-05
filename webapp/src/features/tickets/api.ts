import { api } from "@/lib/api";
import type {
  CreateTicketRequest,
  Ticket,
  TicketListResponse,
  UpdateTicketRequest,
} from "@/types/workspace";

function buildQs(qs: string, after?: string): string {
  const params = new URLSearchParams(qs);
  // Strip page-based params; HubSpot uses cursor-based pagination.
  params.delete("page");
  params.delete("page_size");
  if (after) {
    params.set("after", after);
  }
  const out = params.toString();
  return out ? `?${out}` : "";
}

export const ticketsApi = {
  list: (qs: string, after?: string) =>
    api.get<TicketListResponse>(`/api/tickets${buildQs(qs, after)}`),
  get: (id: string) => api.get<Ticket>(`/api/tickets/${encodeURIComponent(id)}`),
  create: (body: CreateTicketRequest) =>
    api.post<Ticket>(`/api/tickets`, body),
  update: (id: string, body: UpdateTicketRequest) =>
    api.patch<Ticket>(`/api/tickets/${encodeURIComponent(id)}`, body),
};
