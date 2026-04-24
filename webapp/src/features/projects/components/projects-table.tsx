"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  StatusBadge,
  toneForProjectStatus,
} from "@/features/workspace/components/status-badge";
import { PaginationBar } from "@/features/workspace/components/pagination-bar";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import {
  formatDate,
  humanize,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { useProjectsQuery } from "@/features/projects/queries";

const STATUSES = ["active", "on_hold", "completed", "archived"];

export const projectFilterConfigs = [
  {
    key: "status" as const,
    label: "Status",
    options: STATUSES.map((v) => ({ value: v, label: humanize(v) })),
  },
];

export function ProjectsTable() {
  const { filters, toQueryString } = useWorkspaceFilters();
  const qs = toQueryString();
  const { user } = useAuth();
  const isAdmin = isAdminRole(user?.role);
  const router = useRouter();

  const { data, isLoading, isError, error } = useProjectsQuery(qs);

  if (isLoading) {
    return (
      <div className="space-y-2 p-4">
        {Array.from({ length: 6 }).map((_, idx) => (
          <Skeleton key={idx} className="h-10 w-full" />
        ))}
      </div>
    );
  }
  if (isError) {
    return (
      <div className="p-6 text-sm text-destructive">
        Failed to load projects: {(error as Error)?.message ?? "Unknown error"}
      </div>
    );
  }

  const items = data?.items ?? [];
  return (
    <div className="flex flex-col">
      <div className="overflow-x-auto">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Name</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Tasks</TableHead>
              {isAdmin ? <TableHead>Owner</TableHead> : null}
              <TableHead>Updated</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.length === 0 ? (
              <TableRow>
                <TableCell
                  colSpan={isAdmin ? 5 : 4}
                  className="text-center text-muted-foreground"
                >
                  No projects yet.
                </TableCell>
              </TableRow>
            ) : (
              items.map((p) => (
                <TableRow
                  key={p.id}
                  className="cursor-pointer"
                  onClick={() => router.push(`/workspace/projects/${p.id}`)}
                >
                  <TableCell className="font-medium">
                    <Link
                      href={`/workspace/projects/${p.id}`}
                      onClick={(e) => e.stopPropagation()}
                    >
                      {p.name}
                    </Link>
                  </TableCell>
                  <TableCell>
                    <StatusBadge
                      label={humanize(p.status)}
                      tone={toneForProjectStatus(p.status)}
                    />
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {p.task_count}
                  </TableCell>
                  {isAdmin ? (
                    <TableCell className="text-muted-foreground">
                      {p.owner?.display_name ?? p.owner?.email ?? "-"}
                    </TableCell>
                  ) : null}
                  <TableCell className="text-muted-foreground">
                    {formatDate(p.updated_at)}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
      <PaginationBar
        page={filters.page}
        pageSize={filters.page_size}
        total={data?.total ?? 0}
        hasMore={data?.has_more ?? false}
      />
    </div>
  );
}
