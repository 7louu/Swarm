"use client";

import { Button } from "@/components/ui/button";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";

export function PaginationBar({
  page,
  pageSize,
  total,
  hasMore,
}: {
  page: number;
  pageSize: number;
  total: number;
  hasMore: boolean;
}) {
  const { setFilter } = useWorkspaceFilters();
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(page * pageSize, total);

  return (
    <div className="flex items-center justify-between border-t px-4 py-3 text-sm">
      <span className="text-muted-foreground">
        {total === 0
          ? "No results"
          : `Showing ${start}-${end} of ${total}`}
      </span>
      <div className="flex items-center gap-2">
        <Button
          variant="outline"
          size="sm"
          disabled={page <= 1}
          onClick={() => setFilter("page", Math.max(1, page - 1))}
        >
          Previous
        </Button>
        <span className="text-muted-foreground">Page {page}</span>
        <Button
          variant="outline"
          size="sm"
          disabled={!hasMore}
          onClick={() => setFilter("page", page + 1)}
        >
          Next
        </Button>
      </div>
    </div>
  );
}
