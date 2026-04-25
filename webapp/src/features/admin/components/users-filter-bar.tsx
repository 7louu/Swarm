"use client";

import { useEffect, useRef, useState } from "react";
import { Download } from "lucide-react";

import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import { apiUrl } from "@/lib/api";

const ALL_VALUE = "__all__";
const DELETED_VALUE = "__deleted__";
const SEARCH_DEBOUNCE_MS = 250;

const ROLE_LABELS: Record<string, string> = {
  user: "User",
  admin: "Admin",
  super_admin: "Super admin",
};

const STATUS_LABELS: Record<string, string> = {
  true: "Active",
  false: "Inactive",
  [DELETED_VALUE]: "Deleted",
};

/**
 * Map the visible "Status" select value into the underlying URL params we
 * actually push: `is_active=true|false` for active/inactive, or
 * `deleted_only=true` (with no `is_active`) for the soft-deleted view.
 */
function statusValue(filters: {
  is_active?: string;
  deleted_only?: string;
}): string {
  if (filters.deleted_only === "true") return DELETED_VALUE;
  if (filters.is_active === "true") return "true";
  if (filters.is_active === "false") return "false";
  return ALL_VALUE;
}

export function UsersFilterBar() {
  const { filters, setFilter, setFilters, reset } = useWorkspaceFilters();
  const currentStatus = statusValue({
    is_active: filters.is_active,
    deleted_only: filters.deleted_only,
  });

  const hasFilters = Boolean(
    filters.q || filters.role || filters.is_active || filters.deleted_only,
  );

  // --- Debounced search input -------------------------------------------------
  const [searchValue, setSearchValue] = useState(filters.q ?? "");
  const lastPushedRef = useRef<string | undefined>(filters.q);

  // If the URL's `q` changes externally (back/forward, reset), pull it back in.
  useEffect(() => {
    if ((filters.q ?? "") !== searchValue) {
      // External change beats the local edit-in-progress.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setSearchValue(filters.q ?? "");
      lastPushedRef.current = filters.q;
    }
    // We intentionally only react to filters.q here, not searchValue.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filters.q]);

  useEffect(() => {
    const next = searchValue.trim() || undefined;
    if (next === lastPushedRef.current) return;
    const t = window.setTimeout(() => {
      lastPushedRef.current = next;
      setFilter("q", next);
    }, SEARCH_DEBOUNCE_MS);
    return () => window.clearTimeout(t);
  }, [searchValue, setFilter]);

  const handleStatusChange = (value: string) => {
    if (value === ALL_VALUE) {
      setFilters({ is_active: undefined, deleted_only: undefined });
      return;
    }
    if (value === DELETED_VALUE) {
      setFilters({ is_active: undefined, deleted_only: "true" });
      return;
    }
    setFilters({ is_active: value, deleted_only: undefined });
  };

  // --- CSV export -------------------------------------------------------------
  const exportParams = new URLSearchParams();
  if (filters.q) exportParams.set("q", filters.q);
  if (filters.role) exportParams.set("role", filters.role);
  if (filters.is_active) exportParams.set("is_active", filters.is_active);
  if (filters.deleted_only === "true") exportParams.set("deleted_only", "true");
  const exportHref = apiUrl(
    `/api/admin/users.csv${
      exportParams.toString() ? `?${exportParams.toString()}` : ""
    }`,
  );

  return (
    <div className="flex flex-wrap items-center gap-3">
      <div className="flex-1 min-w-[240px]">
        <Input
          name="q"
          type="search"
          placeholder="Search by email or name..."
          value={searchValue}
          onChange={(e) => setSearchValue(e.target.value)}
          aria-label="Search users"
        />
      </div>

      <Select
        value={filters.role ?? ALL_VALUE}
        onValueChange={(value) =>
          setFilter("role", value === ALL_VALUE ? undefined : (value as string))
        }
      >
        <SelectTrigger className="w-[160px]">
          <SelectValue placeholder="Role">
            {(value: unknown) =>
              typeof value === "string" && value !== ALL_VALUE
                ? (ROLE_LABELS[value] ?? value)
                : "All roles"
            }
          </SelectValue>
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={ALL_VALUE}>All roles</SelectItem>
          <SelectItem value="user">User</SelectItem>
          <SelectItem value="admin">Admin</SelectItem>
          <SelectItem value="super_admin">Super admin</SelectItem>
        </SelectContent>
      </Select>

      <Select
        value={currentStatus}
        onValueChange={(v) => handleStatusChange(v ?? ALL_VALUE)}
      >
        <SelectTrigger className="w-[160px]">
          <SelectValue placeholder="Status">
            {(value: unknown) =>
              typeof value === "string" && value !== ALL_VALUE
                ? (STATUS_LABELS[value] ?? value)
                : "All statuses"
            }
          </SelectValue>
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={ALL_VALUE}>All statuses</SelectItem>
          <SelectItem value="true">Active</SelectItem>
          <SelectItem value="false">Inactive</SelectItem>
          <SelectItem value={DELETED_VALUE}>Deleted</SelectItem>
        </SelectContent>
      </Select>

      {hasFilters ? (
        <Button type="button" variant="ghost" onClick={reset}>
          Clear
        </Button>
      ) : null}

      <a
        href={exportHref}
        download
        className={`${buttonVariants({ variant: "outline", size: "sm" })} ml-auto`}
      >
        <Download className="size-4" aria-hidden />
        Export CSV
      </a>
    </div>
  );
}
