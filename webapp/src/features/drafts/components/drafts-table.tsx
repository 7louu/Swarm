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
  toneForDraftStatus,
} from "@/features/workspace/components/status-badge";
import { PaginationBar } from "@/features/workspace/components/pagination-bar";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import {
  formatDate,
  humanize,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { useDraftsQuery } from "@/features/drafts/queries";

const STATUSES = [
  "pending",
  "draft",
  "approved",
  "rejected",
  "scheduled",
  "published",
  "failed",
];

export const draftFilterConfigs = [
  {
    key: "status" as const,
    label: "Status",
    options: STATUSES.map((v) => ({ value: v, label: humanize(v) })),
  },
];

function truncate(text: string, max = 80) {
  if (text.length <= max) return text;
  return text.slice(0, max - 1) + "...";
}

export function DraftsTable() {
  const { filters, toQueryString } = useWorkspaceFilters();
  const qs = toQueryString();
  const { user } = useAuth();
  const isAdmin = isAdminRole(user?.role);
  const router = useRouter();

  const { data, isLoading, isError, error } = useDraftsQuery(qs);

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
        Failed to load drafts: {(error as Error)?.message ?? "Unknown error"}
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
              <TableHead>Content</TableHead>
              <TableHead>Platform</TableHead>
              <TableHead>Status</TableHead>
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
                  No drafts yet.
                </TableCell>
              </TableRow>
            ) : (
              items.map((d) => (
                <TableRow
                  key={d.id}
                  className="cursor-pointer"
                  onClick={() => router.push(`/workspace/drafts/${d.id}`)}
                >
                  <TableCell className="font-medium">
                    <Link
                      href={`/workspace/drafts/${d.id}`}
                      onClick={(e) => e.stopPropagation()}
                    >
                      {truncate(d.content)}
                    </Link>
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {humanize(d.platform)}
                  </TableCell>
                  <TableCell>
                    <StatusBadge
                      label={humanize(d.status)}
                      tone={toneForDraftStatus(d.status)}
                    />
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {formatDate(d.scheduled_at)}
                  </TableCell>
                  {isAdmin ? (
                    <TableCell className="text-muted-foreground">
                      {d.owner?.display_name ?? d.owner?.email ?? "-"}
                    </TableCell>
                  ) : null}
                  <TableCell className="text-muted-foreground">
                    {formatDate(d.updated_at)}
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
