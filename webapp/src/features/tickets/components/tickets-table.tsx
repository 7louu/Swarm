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
  toneForTicketStatus,
} from "@/features/workspace/components/status-badge";
import {
  formatDate,
  humanize,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import { PaginationBar } from "@/features/workspace/components/pagination-bar";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import { useAuth } from "@/hooks/use-auth";
import { useTicketsQuery } from "@/features/tickets/queries";

const TICKET_STATUSES = ["open", "in_progress", "resolved", "closed"];
const TICKET_PRIORITIES = ["low", "medium", "high", "urgent"];

export const ticketFilterConfigs = [
  {
    key: "status" as const,
    label: "Status",
    options: TICKET_STATUSES.map((v) => ({ value: v, label: humanize(v) })),
  },
  {
    key: "priority" as const,
    label: "Priority",
    options: TICKET_PRIORITIES.map((v) => ({ value: v, label: humanize(v) })),
  },
];

export function TicketsTable() {
  const { filters, toQueryString } = useWorkspaceFilters();
  const qs = toQueryString();
  const { user } = useAuth();
  const isAdmin = isAdminRole(user?.role);
  const router = useRouter();

  const { data, isLoading, isError, error } = useTicketsQuery(qs);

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
        Failed to load tickets: {(error as Error)?.message ?? "Unknown error"}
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
              <TableHead>Status</TableHead>
              <TableHead>Priority</TableHead>
              <TableHead>Assigned to</TableHead>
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
                  No tickets yet. Ask an agent in chat to create one.
                </TableCell>
              </TableRow>
            ) : (
              items.map((t) => (
                <TableRow
                  key={t.id}
                  className="cursor-pointer"
                  onClick={() => router.push(`/workspace/tickets/${t.id}`)}
                >
                  <TableCell className="font-medium">
                    <Link
                      href={`/workspace/tickets/${t.id}`}
                      onClick={(e) => e.stopPropagation()}
                    >
                      {t.title}
                    </Link>
                  </TableCell>
                  <TableCell>
                    <StatusBadge
                      label={humanize(t.status)}
                      tone={toneForTicketStatus(t.status)}
                    />
                  </TableCell>
                  <TableCell>
                    <StatusBadge
                      label={humanize(t.priority)}
                      tone={toneForPriority(t.priority)}
                    />
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {t.assigned_to ?? "-"}
                  </TableCell>
                  {isAdmin ? (
                    <TableCell className="text-muted-foreground">
                      {t.owner?.display_name ?? t.owner?.email ?? "-"}
                    </TableCell>
                  ) : null}
                  <TableCell className="text-muted-foreground">
                    {formatDate(t.updated_at)}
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
