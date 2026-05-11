"use client";

import {
  EntityList,
  type EntityColumn,
} from "@/features/workspace/components/entity-list";
import { EmptyState } from "@/features/workspace/components/empty-state";
import { Button } from "@/components/ui/button";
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
import { Inbox, Plug } from "lucide-react";
import Link from "next/link";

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

function isIntegrationRequiredError(err: unknown): boolean {
  if (!err || typeof err !== "object") return false;
  const e = err as { status?: number; data?: { detail?: { error?: string } } };
  return e.status === 409 && e.data?.detail?.error === "integration_required";
}

export function TicketsTable({ onRowClick }: TicketsTableProps = {}) {
  const { filters, toQueryString, setFilters } = useWorkspaceFilters();
  const qs = toQueryString();
  const { user } = useAuth();
  const isAdmin = isAdminRole(user?.role);

  const {
    data,
    isLoading,
    error,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
  } = useTicketsQuery(qs);

  const items = data?.pages.flatMap((p) => p.items) ?? [];

  if (isIntegrationRequiredError(error)) {
    return (
      <EmptyState
        icon={Plug}
        title="Connect HubSpot to view tickets"
        description="Tickets are stored in HubSpot. Connect your HubSpot account from Studio > Integrations to start managing tickets."
        action={
          <Link
            href="/studio/integrations"
            className="inline-flex h-9 items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground shadow hover:bg-primary/90"
          >
            Open Integrations
          </Link>
        }
      />
    );
  }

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
      rows={items}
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
        hasNextPage ? (
          <div className="flex justify-center p-3">
            <Button
              variant="outline"
              size="sm"
              onClick={() => fetchNextPage()}
              disabled={isFetchingNextPage}
            >
              {isFetchingNextPage ? "Loading..." : "Load more"}
            </Button>
          </div>
        ) : null
      }
    />
  );
}
