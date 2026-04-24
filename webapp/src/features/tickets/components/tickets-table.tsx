"use client";

import {
  EntityList,
  type EntityColumn,
} from "@/features/workspace/components/entity-list";
import { EmptyState } from "@/features/workspace/components/empty-state";
import { PaginationBar } from "@/features/workspace/components/pagination-bar";
import {
  StatusBadge,
  toneForPriority,
  toneForTicketStatus,
} from "@/features/workspace/components/status-badge";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import {
  formatDate,
  humanize,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { useTicketsQuery } from "@/features/tickets/queries";
import type { Ticket } from "@/types/workspace";
import { Inbox } from "lucide-react";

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

interface TicketsTableProps {
  onRowClick?: (ticket: Ticket) => void;
}

export function TicketsTable({ onRowClick }: TicketsTableProps = {}) {
  const { filters, toQueryString, setFilters } = useWorkspaceFilters();
  const qs = toQueryString();
  const { user } = useAuth();
  const isAdmin = isAdminRole(user?.role);

  const { data, isLoading, error } = useTicketsQuery(qs);

  const columns: EntityColumn<Ticket>[] = [
    {
      key: "title",
      header: "Title",
      cell: (t) => <span className="font-medium text-foreground">{t.title}</span>,
      className: "max-w-xs",
    },
    {
      key: "status",
      header: "Status",
      sortKey: "status",
      cell: (t) => (
        <StatusBadge
          label={humanize(t.status)}
          tone={toneForTicketStatus(t.status)}
        />
      ),
    },
    {
      key: "priority",
      header: "Priority",
      sortKey: "priority",
      cell: (t) => (
        <StatusBadge
          label={humanize(t.priority)}
          tone={toneForPriority(t.priority)}
        />
      ),
    },
    {
      key: "assigned_to",
      header: "Assigned",
      cell: (t) => (
        <span className="text-muted-foreground">{t.assigned_to ?? "-"}</span>
      ),
    },
    {
      key: "owner",
      header: "Owner",
      adminOnly: true,
      cell: (t) => (
        <span className="text-muted-foreground">
          {t.owner?.display_name ?? t.owner?.email ?? "-"}
        </span>
      ),
    },
    {
      key: "updated_at",
      header: "Updated",
      sortKey: "updated_at",
      cell: (t) => (
        <span className="text-muted-foreground">{formatDate(t.updated_at)}</span>
      ),
    },
  ];

  return (
    <EntityList<Ticket>
      columns={columns}
      rows={data?.items}
      getRowId={(t) => t.id}
      getRowHref={(t) => `/workspace/tickets/${t.id}`}
      onRowClick={onRowClick}
      loading={isLoading}
      error={error}
      isAdmin={isAdmin}
      sort={{ sort: filters.sort, order: filters.order }}
      onSortChange={(next) => setFilters(next)}
      emptyState={
        <EmptyState
          icon={Inbox}
          title="No tickets yet"
          description="Tickets land here when the support agent routes a request. Ask an agent in chat to open one."
        />
      }
      mobileCardRenderer={(t) => (
        <div className="flex flex-col gap-2">
          <div className="flex items-start justify-between gap-3">
            <span className="text-sm font-medium text-foreground">{t.title}</span>
            <span className="text-[10px] text-muted-foreground">
              {formatDate(t.updated_at)}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <StatusBadge
              label={humanize(t.status)}
              tone={toneForTicketStatus(t.status)}
            />
            <StatusBadge
              label={humanize(t.priority)}
              tone={toneForPriority(t.priority)}
            />
            {t.assigned_to ? (
              <span className="text-[11px] text-muted-foreground">
                {t.assigned_to}
              </span>
            ) : null}
          </div>
        </div>
      )}
      footer={
        <PaginationBar
          page={filters.page}
          pageSize={filters.page_size}
          total={data?.total ?? 0}
          hasMore={data?.has_more ?? false}
        />
      }
    />
  );
}
