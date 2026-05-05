"use client";

import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import type {
  CreateLeadRequest,
  Lead,
  LeadListResponse,
  UpdateLeadRequest,
} from "@/types/workspace";
import { leadsApi } from "./api";

export const leadKeys = {
  all: ["leads"] as const,
  list: (qs: string) => [...leadKeys.all, "list", qs] as const,
  detail: (id: string) => [...leadKeys.all, "detail", id] as const,
};

export function useLeadsQuery(qs: string) {
  return useInfiniteQuery<LeadListResponse>({
    queryKey: leadKeys.list(qs),
    queryFn: ({ pageParam }) =>
      leadsApi.list(qs, pageParam as string | undefined),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useLeadQuery(id: string | null) {
  return useQuery<Lead>({
    queryKey: id ? leadKeys.detail(id) : leadKeys.all,
    queryFn: () => leadsApi.get(id as string),
    enabled: Boolean(id),
  });
}

export function useUpdateLeadMutation(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: UpdateLeadRequest) => leadsApi.update(id, body),
    onSuccess: (lead) => {
      qc.setQueryData(leadKeys.detail(id), lead);
      qc.invalidateQueries({ queryKey: leadKeys.all });
    },
  });
}

export function useCreateLeadMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateLeadRequest) => leadsApi.create(body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: leadKeys.all });
    },
  });
}
