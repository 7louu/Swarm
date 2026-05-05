"use client";

import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import type {
  Ticket,
  TicketListResponse,
  UpdateTicketRequest,
} from "@/types/workspace";
import { ticketsApi } from "./api";

export const ticketKeys = {
  all: ["tickets"] as const,
  list: (qs: string) => [...ticketKeys.all, "list", qs] as const,
  detail: (id: string) => [...ticketKeys.all, "detail", id] as const,
};

export function useTicketsQuery(qs: string) {
  return useInfiniteQuery<TicketListResponse>({
    queryKey: ticketKeys.list(qs),
    queryFn: ({ pageParam }) =>
      ticketsApi.list(qs, pageParam as string | undefined),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useTicketQuery(id: string | null) {
  return useQuery<Ticket>({
    queryKey: id ? ticketKeys.detail(id) : ticketKeys.all,
    queryFn: () => ticketsApi.get(id as string),
    enabled: Boolean(id),
  });
}

export function useUpdateTicketMutation(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: UpdateTicketRequest) => ticketsApi.update(id, body),
    onSuccess: (ticket) => {
      qc.setQueryData(ticketKeys.detail(id), ticket);
      qc.invalidateQueries({ queryKey: ticketKeys.all });
    },
  });
}
