import { api } from "@/lib/api";
import type { MetaResponse, SearchResponse, SectionResponse, TreeNode } from "./types";

export const docsApi = {
  tree: () => api.get<TreeNode[]>("/api/docs/tree"),

  section: (slug: string) =>
    api.get<SectionResponse>(`/api/docs/section/${slug}`),

  search: (q: string, limit = 20) =>
    api.get<SearchResponse>(`/api/docs/search?q=${encodeURIComponent(q)}&limit=${limit}`),

  meta: () => api.get<MetaResponse>("/api/docs/meta"),

  reindex: () => api.post<{ status: string; doc_count: number }>("/api/docs/reindex"),
};
