"use client";

import { CalendarClock } from "lucide-react";

import {
  EntityList,
  type EntityColumn,
} from "@/features/workspace/components/entity-list";
import { EmptyState } from "@/features/workspace/components/empty-state";
import { PaginationBar } from "@/features/workspace/components/pagination-bar";
import {
  StatusBadge,
  toneForPriority,
} from "@/features/workspace/components/status-badge";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import {
  formatDate,
  humanize,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { useEventsQuery } from "@/features/events/queries";
import type { EventItem } from "@/types/workspace";

const EVENT_STATUSES = ["pending", "in_progress", "completed"];
const EVENT_PRIORITIES = ["low", "medium", "high"];

export const eventFilterConfigs: {
  key: "status" | "priority" | "source" | "assigned_to";
  label: string;
  options: { value: string; label: string }[];
}[] = [
  {
    key: "status" as const,
    label: "Status",
    options: EVENT_STATUSES.map((v) => ({ value: v, label: humanize(v) })),
  },
  {
    key: "priority" as const,
    label: "Priority",
    options: EVENT_PRIORITIES.map((v) => ({ value: v, label: humanize(v) })),
  },
];

interface EventsTableProps {
  onRowClick?: (event: EventItem) => void;
}

export function EventsTable({ onRowClick }: EventsTableProps = {}) {
  const { filters, toQueryString } = useWorkspaceFilters();
  const qs = toQueryString();
  const { user } = useAuth();
  const isAdmin = isAdminRole(user?.role);

  const { data, isLoading, error } = useEventsQuery(qs);

  const columns: EntityColumn<EventItem>[] = [
    {
      key: "title",
      header: "Title",
      cell: (e) => <span className="font-medium text-foreground">{e.title}</span>,
    },
    {
      key: "type",
      header: "Type",
      cell: (e) => (
        <span className="text-muted-foreground">{humanize(e.type)}</span>
      ),
    },
    {
      key: "priority",
      header: "Priority",
      cell: (e) => (
        <StatusBadge label={humanize(e.priority)} tone={toneForPriority(e.priority)} />
      ),
    },
    {
      key: "scheduled",
      header: "Scheduled",
      cell: (e) => (
        <span className="text-muted-foreground">{formatDate(e.scheduled_at)}</span>
      ),
    },
    {
      key: "owner",
      header: "Owner",
      adminOnly: true,
      cell: (e) => (
        <span className="text-muted-foreground">
          {e.owner?.display_name ?? e.owner?.email ?? "-"}
        </span>
      ),
    },
    {
      key: "updated_at",
      header: "Updated",
      cell: (e) => (
        <span className="text-muted-foreground">{formatDate(e.updated_at)}</span>
      ),
    },
  ];

  return (
    <EntityList<EventItem>
      columns={columns}
      rows={data?.items}
      getRowId={(e) => e.id}
      getRowHref={(e) => `/workspace/automation/runs/${e.id}`}
      onRowClick={onRowClick}
      loading={isLoading}
      error={error}
      isAdmin={isAdmin}
      emptyState={
        <EmptyState
          icon={CalendarClock}
          title="No events yet"
          description="Events tracked by the marketing agent will appear here."
        />
      }
      mobileCardRenderer={(e) => (
        <div className="flex flex-col gap-2">
          <div className="flex items-start justify-between gap-3">
            <span className="text-sm font-medium text-foreground">{e.title}</span>
            <span className="text-[10px] text-muted-foreground">
              {formatDate(e.scheduled_at)}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] text-muted-foreground">
              {humanize(e.type)}
            </span>
            <StatusBadge
              label={humanize(e.priority)}
              tone={toneForPriority(e.priority)}
            />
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
