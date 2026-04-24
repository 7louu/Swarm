import { api } from "@/lib/api";
import type { EventItem, EventListResponse } from "@/types/workspace";

export const eventsApi = {
  list: (qs: string) =>
    api.get<EventListResponse>(`/api/events${qs ? `?${qs}` : ""}`),
  get: (id: string) =>
    api.get<EventItem>(`/api/events/${encodeURIComponent(id)}`),
  update: (id: string, body: Partial<EventItem>) =>
    api.patch<EventItem>(`/api/events/${encodeURIComponent(id)}`, body),
};
