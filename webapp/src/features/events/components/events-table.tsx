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
  toneForPriority,
} from "@/features/workspace/components/status-badge";
import { PaginationBar } from "@/features/workspace/components/pagination-bar";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import {
  formatDate,
  humanize,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { useEventsQuery } from "@/features/events/queries";

export const eventFilterConfigs = [];

export function EventsTable() {
  const { filters, toQueryString } = useWorkspaceFilters();
  const qs = toQueryString();
  const { user } = useAuth();
  const isAdmin = isAdminRole(user?.role);
  const router = useRouter();

  const { data, isLoading, isError, error } = useEventsQuery(qs);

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
        Failed to load events: {(error as Error)?.message ?? "Unknown error"}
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
              <TableHead>Title</TableHead>
              <TableHead>Type</TableHead>
              <TableHead>Priority</TableHead>
              <TableHead>Scheduled</TableHead>
              {isAdmin ? <TableHead>Owner</TableHead> : null}
              <TableHead>Updated</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.length === 0 ? (
              <TableRow>
                <TableCell
                  colSpan={isAdmin ? 6 : 5}
                  className="text-center text-muted-foreground"
                >
                  No events yet.
                </TableCell>
              </TableRow>
            ) : (
              items.map((e) => (
                <TableRow
                  key={e.id}
                  className="cursor-pointer"
                  onClick={() => router.push(`/workspace/events/${e.id}`)}
                >
                  <TableCell className="font-medium">
                    <Link
                      href={`/workspace/events/${e.id}`}
                      onClick={(ev) => ev.stopPropagation()}
                    >
                      {e.title}
                    </Link>
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {humanize(e.type)}
                  </TableCell>
                  <TableCell>
                    <StatusBadge
                      label={humanize(e.priority)}
                      tone={toneForPriority(e.priority)}
                    />
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {formatDate(e.scheduled_at)}
                  </TableCell>
                  {isAdmin ? (
                    <TableCell className="text-muted-foreground">
                      {e.owner?.display_name ?? e.owner?.email ?? "-"}
                    </TableCell>
                  ) : null}
                  <TableCell className="text-muted-foreground">
                    {formatDate(e.updated_at)}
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
