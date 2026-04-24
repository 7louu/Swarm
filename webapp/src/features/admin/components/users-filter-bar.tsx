"use client";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";

const ALL_VALUE = "__all__";

export function UsersFilterBar() {
  const { filters, setFilter, reset } = useWorkspaceFilters();

  const hasFilters = Boolean(
    filters.q || filters.role || filters.is_active,
  );

  return (
    <div className="flex flex-wrap items-center gap-3">
      <form
        className="flex-1 min-w-[240px]"
        onSubmit={(event) => {
          event.preventDefault();
          const input = event.currentTarget.elements.namedItem(
            "q",
          ) as HTMLInputElement | null;
          setFilter("q", input?.value || undefined);
        }}
      >
        <Input
          name="q"
          type="search"
          placeholder="Search by email or name..."
          defaultValue={filters.q ?? ""}
          key={filters.q ?? ""}
        />
      </form>

      <Select
        value={filters.role ?? ALL_VALUE}
        onValueChange={(value) =>
          setFilter("role", value === ALL_VALUE ? undefined : value)
        }
      >
        <SelectTrigger className="w-[160px]">
          <SelectValue placeholder="Role" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={ALL_VALUE}>All roles</SelectItem>
          <SelectItem value="user">User</SelectItem>
          <SelectItem value="admin">Admin</SelectItem>
          <SelectItem value="super_admin">Super admin</SelectItem>
        </SelectContent>
      </Select>

      <Select
        value={filters.is_active ?? ALL_VALUE}
        onValueChange={(value) =>
          setFilter("is_active", value === ALL_VALUE ? undefined : value)
        }
      >
        <SelectTrigger className="w-[160px]">
          <SelectValue placeholder="Status" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={ALL_VALUE}>All statuses</SelectItem>
          <SelectItem value="true">Active</SelectItem>
          <SelectItem value="false">Inactive</SelectItem>
        </SelectContent>
      </Select>

      {hasFilters ? (
        <Button type="button" variant="ghost" onClick={reset}>
          Clear
        </Button>
      ) : null}
    </div>
  );
}
