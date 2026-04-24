"use client";

import { useQuery, useQueryClient, useMutation } from "@tanstack/react-query";

import type { EventItem, EventListResponse } from "@/types/workspace";
import { eventsApi } from "./api";

export const eventKeys = {
  all: ["events"] as const,
  list: (qs: string) => [...eventKeys.all, "list", qs] as const,
  detail: (id: string) => [...eventKeys.all, "detail", id] as const,
};

export function useEventsQuery(qs: string) {
  return useQuery<EventListResponse>({
    queryKey: eventKeys.list(qs),
    queryFn: () => eventsApi.list(qs),
  });
}

export function useEventQuery(id: string | null) {
  return useQuery<EventItem>({
    queryKey: id ? eventKeys.detail(id) : eventKeys.all,
    queryFn: () => eventsApi.get(id as string),
    enabled: Boolean(id),
  });
}

export function useUpdateEventMutation(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<EventItem>) => eventsApi.update(id, body),
    onSuccess: (event) => {
      qc.setQueryData(eventKeys.detail(id), event);
      qc.invalidateQueries({ queryKey: eventKeys.all });
    },
  });
}
