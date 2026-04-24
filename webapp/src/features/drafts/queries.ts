"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import type {
  ContentDraft,
  ContentDraftListResponse,
} from "@/types/workspace";
import { draftsApi } from "./api";

export const draftKeys = {
  all: ["drafts"] as const,
  list: (qs: string) => [...draftKeys.all, "list", qs] as const,
  detail: (id: string) => [...draftKeys.all, "detail", id] as const,
};

export function useDraftsQuery(qs: string) {
  return useQuery<ContentDraftListResponse>({
    queryKey: draftKeys.list(qs),
    queryFn: () => draftsApi.list(qs),
  });
}

export function useDraftQuery(id: string | null) {
  return useQuery<ContentDraft>({
    queryKey: id ? draftKeys.detail(id) : draftKeys.all,
    queryFn: () => draftsApi.get(id as string),
    enabled: Boolean(id),
  });
}

export function useApproveDraftMutation(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => draftsApi.approve(id),
    onSuccess: (draft) => {
      qc.setQueryData(draftKeys.detail(id), draft);
      qc.invalidateQueries({ queryKey: draftKeys.all });
    },
  });
}

export function useRejectDraftMutation(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (reason?: string) => draftsApi.reject(id, reason),
    onSuccess: (draft) => {
      qc.setQueryData(draftKeys.detail(id), draft);
      qc.invalidateQueries({ queryKey: draftKeys.all });
    },
  });
}
