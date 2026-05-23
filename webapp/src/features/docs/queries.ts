"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { docsApi } from "./api";

export const docsKeys = {
  all: ["docs"] as const,
  tree: () => [...docsKeys.all, "tree"] as const,
  section: (slug: string) => [...docsKeys.all, "section", slug] as const,
  search: (q: string) => [...docsKeys.all, "search", q] as const,
  meta: () => [...docsKeys.all, "meta"] as const,
};

export function useDocsTreeQuery() {
  return useQuery({
    queryKey: docsKeys.tree(),
    queryFn: () => docsApi.tree(),
    staleTime: 5 * 60 * 1000,
  });
}

export function useDocsSectionQuery(slug: string) {
  return useQuery({
    queryKey: docsKeys.section(slug),
    queryFn: () => docsApi.section(slug),
    enabled: !!slug,
    staleTime: 60 * 1000,
  });
}

export function useDocsSearchQuery(q: string) {
  return useQuery({
    queryKey: docsKeys.search(q),
    queryFn: () => docsApi.search(q),
    enabled: q.length > 1,
    staleTime: 30 * 1000,
  });
}

export function useDocsMetaQuery() {
  return useQuery({
    queryKey: docsKeys.meta(),
    queryFn: () => docsApi.meta(),
    staleTime: 60 * 1000,
  });
}

export function useDocsReindexMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => docsApi.reindex(),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: docsKeys.all });
    },
  });
}
