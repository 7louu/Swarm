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

export interface FilterOption {
  value: string;
  label: string;
}

export interface WorkspaceFilterBarProps {
  searchPlaceholder?: string;
  filters: {
    key: "status" | "priority" | "source" | "assigned_to";
    label: string;
    options: FilterOption[];
  }[];
}

const ALL_VALUE = "__all__";

export function WorkspaceFilterBar({
  searchPlaceholder = "Search...",
  filters: filterConfigs,
}: WorkspaceFilterBarProps) {
  const { filters, setFilter, setFilters, reset } = useWorkspaceFilters();

  return (
    <div className="flex flex-wrap items-center gap-3">
      <form
        className="flex-1 min-w-[240px]"
        onSubmit={(event) => {
          event.preventDefault();
          const input = event.currentTarget.elements.namedItem(
            "q"
          ) as HTMLInputElement | null;
          setFilter("q", input?.value || undefined);
        }}
      >
        <Input
          name="q"
          type="search"
          placeholder={searchPlaceholder}
          defaultValue={filters.q ?? ""}
          key={filters.q ?? ""}
        />
      </form>
      {filterConfigs.map((cfg) => (
        <Select
          key={cfg.key}
          value={filters[cfg.key] ?? ALL_VALUE}
          onValueChange={(value) =>
            setFilter(cfg.key, value === ALL_VALUE ? undefined : value)
          }
        >
          <SelectTrigger className="w-[160px]">
            <SelectValue placeholder={`All ${cfg.label.toLowerCase()}`}>
              {(value: string) =>
                value === ALL_VALUE
                  ? `All ${cfg.label.toLowerCase()}`
                  : (cfg.options.find((o) => o.value === value)?.label ?? value)
              }
            </SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL_VALUE}>All {cfg.label.toLowerCase()}</SelectItem>
            {cfg.options.map((opt) => (
              <SelectItem key={opt.value} value={opt.value}>
                {opt.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      ))}
      <Button
        type="button"
        variant="ghost"
        onClick={() => {
          // Preserve nothing; hard reset of URL.
          reset();
          // setFilters kept for API surface parity.
          void setFilters;
        }}
      >
        Reset
      </Button>
    </div>
  );
}
