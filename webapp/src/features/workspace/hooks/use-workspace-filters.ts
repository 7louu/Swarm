"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useMemo } from "react";

/**
 * URL-backed filter state for workspace list pages.
 *
 * The URL (`searchParams`) is the single source of truth. We do not mirror
 * values into React state — that would cause hydration mismatches and
 * double-render issues. Callers read `filters` and call `setFilter` /
 * `setFilters` to push new values into the URL; the `usePathname` +
 * `useSearchParams` hooks re-render on every navigation.
 */
export interface WorkspaceFiltersState {
  q?: string;
  status?: string;
  priority?: string;
  source?: string;
  assigned_to?: string;
  role?: string;
  is_active?: string;
  deleted_only?: string;
  sort?: string;
  order?: "asc" | "desc";
  page: number;
  page_size: number;
}

export interface UseWorkspaceFiltersOptions {
  defaultSort?: string;
  defaultOrder?: "asc" | "desc";
  defaultPageSize?: number;
}

export function useWorkspaceFilters(
  options: UseWorkspaceFiltersOptions = {}
): {
  filters: WorkspaceFiltersState;
  setFilter: (
    key: keyof WorkspaceFiltersState,
    value: string | number | undefined | null
  ) => void;
  setFilters: (patch: Partial<WorkspaceFiltersState>) => void;
  reset: () => void;
  toQueryString: () => string;
} {
  const {
    defaultSort = "created_at",
    defaultOrder = "desc",
    defaultPageSize = 20,
  } = options;

  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const filters = useMemo<WorkspaceFiltersState>(() => {
    const get = (k: string) => searchParams.get(k) ?? undefined;
    const pageRaw = Number(searchParams.get("page"));
    const sizeRaw = Number(searchParams.get("page_size"));
    const order = get("order");
    return {
      q: get("q") || undefined,
      status: get("status") || undefined,
      priority: get("priority") || undefined,
      source: get("source") || undefined,
      assigned_to: get("assigned_to") || undefined,
      role: get("role") || undefined,
      is_active: get("is_active") || undefined,
      deleted_only: get("deleted_only") || undefined,
      sort: get("sort") || defaultSort,
      order: order === "asc" || order === "desc" ? order : defaultOrder,
      page: Number.isFinite(pageRaw) && pageRaw > 0 ? pageRaw : 1,
      page_size:
        Number.isFinite(sizeRaw) && sizeRaw > 0 ? sizeRaw : defaultPageSize,
    };
  }, [searchParams, defaultSort, defaultOrder, defaultPageSize]);

  const pushParams = useCallback(
    (next: URLSearchParams) => {
      const qs = next.toString();
      router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
    },
    [pathname, router]
  );

  const setFilters = useCallback(
    (patch: Partial<WorkspaceFiltersState>) => {
      const next = new URLSearchParams(searchParams.toString());
      // When any filter other than page changes we reset to page 1.
      const resetPage = Object.keys(patch).some(
        (k) => k !== "page" && k !== "page_size"
      );
      for (const [key, value] of Object.entries(patch)) {
        if (value === undefined || value === "" || value === null) {
          next.delete(key);
        } else {
          next.set(key, String(value));
        }
      }
      if (resetPage) {
        next.delete("page");
      }
      pushParams(next);
    },
    [searchParams, pushParams]
  );

  const setFilter = useCallback(
    (
      key: keyof WorkspaceFiltersState,
      value: string | number | undefined | null
    ) => {
      setFilters({ [key]: value } as Partial<WorkspaceFiltersState>);
    },
    [setFilters]
  );

  const reset = useCallback(() => {
    pushParams(new URLSearchParams());
  }, [pushParams]);

  const toQueryString = useCallback(() => {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(filters)) {
      if (v === undefined || v === "" || v === null) continue;
      params.set(k, String(v));
    }
    return params.toString();
  }, [filters]);

  return { filters, setFilter, setFilters, reset, toQueryString };
}
