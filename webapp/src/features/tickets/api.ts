import { api } from "@/lib/api";
import type {
  Ticket,
  TicketListResponse,
  UpdateTicketRequest,
} from "@/types/workspace";

export const ticketsApi = {
  list: (qs: string) =>
    api.get<TicketListResponse>(`/api/tickets${qs ? `?${qs}` : ""}`),
  get: (id: string) => api.get<Ticket>(`/api/tickets/${encodeURIComponent(id)}`),
  update: (id: string, body: UpdateTicketRequest) =>
    api.patch<Ticket>(`/api/tickets/${encodeURIComponent(id)}`, body),
};
