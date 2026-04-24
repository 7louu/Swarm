"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import type {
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
  return useQuery<LeadListResponse>({
    queryKey: leadKeys.list(qs),
    queryFn: () => leadsApi.list(qs),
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
