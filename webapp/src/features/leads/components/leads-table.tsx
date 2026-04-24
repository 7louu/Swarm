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
  toneForLeadStatus,
} from "@/features/workspace/components/status-badge";
import { PaginationBar } from "@/features/workspace/components/pagination-bar";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import {
  formatDate,
  humanize,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { useLeadsQuery } from "@/features/leads/queries";

const STATUSES = ["new", "contacted", "qualified", "converted", "lost"];
const SOURCES = ["linkedin", "website", "referral", "event", "other"];

export const leadFilterConfigs = [
  {
    key: "status" as const,
    label: "Status",
    options: STATUSES.map((v) => ({ value: v, label: humanize(v) })),
  },
  {
    key: "source" as const,
    label: "Source",
    options: SOURCES.map((v) => ({ value: v, label: humanize(v) })),
  },
];

export function LeadsTable() {
  const { filters, toQueryString } = useWorkspaceFilters();
  const qs = toQueryString();
  const { user } = useAuth();
  const isAdmin = isAdminRole(user?.role);
  const router = useRouter();

  const { data, isLoading, isError, error } = useLeadsQuery(qs);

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
        Failed to load leads: {(error as Error)?.message ?? "Unknown error"}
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
              <TableHead>Email</TableHead>
              <TableHead>Company</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Source</TableHead>
              {isAdmin ? <TableHead>Owner</TableHead> : null}
              <TableHead>Updated</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.length === 0 ? (
              <TableRow>
                <TableCell
                  colSpan={isAdmin ? 7 : 6}
                  className="text-center text-muted-foreground"
                >
                  No leads yet.
                </TableCell>
              </TableRow>
            ) : (
              items.map((l) => (
                <TableRow
                  key={l.id}
                  className="cursor-pointer"
                  onClick={() => router.push(`/workspace/leads/${l.id}`)}
                >
                  <TableCell className="font-medium">
                    <Link
                      href={`/workspace/leads/${l.id}`}
                      onClick={(e) => e.stopPropagation()}
                    >
                      {l.name}
                    </Link>
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {l.email ?? "-"}
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {l.company ?? "-"}
                  </TableCell>
                  <TableCell>
                    <StatusBadge
                      label={humanize(l.status)}
                      tone={toneForLeadStatus(l.status)}
                    />
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {humanize(l.source)}
                  </TableCell>
                  {isAdmin ? (
                    <TableCell className="text-muted-foreground">
                      {l.owner?.display_name ?? l.owner?.email ?? "-"}
                    </TableCell>
                  ) : null}
                  <TableCell className="text-muted-foreground">
                    {formatDate(l.updated_at)}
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
