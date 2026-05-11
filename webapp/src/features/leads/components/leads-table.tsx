"use client";

import { Plug, Target } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import {
  EntityList,
  type EntityColumn,
} from "@/features/workspace/components/entity-list";
import { EmptyState } from "@/features/workspace/components/empty-state";
import {
  StatusBadge,
  toneForLeadStatus,
} from "@/features/workspace/components/status-badge";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import {
  formatDate,
  humanize,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { useLeadsQuery } from "@/features/leads/queries";
import type { Lead } from "@/types/workspace";

const LEAD_STATUSES = ["new", "contacted", "qualified", "converted", "lost"];
const LEAD_SOURCES = ["linkedin", "website", "referral", "event", "other"];

export const leadFilterConfigs = [
  {
    key: "status" as const,
    label: "Status",
    options: LEAD_STATUSES.map((v) => ({ value: v, label: humanize(v) })),
  },
  {
    key: "source" as const,
    label: "Source",
    options: LEAD_SOURCES.map((v) => ({ value: v, label: humanize(v) })),
  },
];

interface LeadsTableProps {
  onRowClick?: (lead: Lead) => void;
}

function isIntegrationRequiredError(err: unknown): boolean {
  if (!err || typeof err !== "object") return false;
  const e = err as { status?: number; data?: { detail?: { error?: string } } };
  return e.status === 409 && e.data?.detail?.error === "integration_required";
}

export function LeadsTable({ onRowClick }: LeadsTableProps = {}) {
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
  } = useLeadsQuery(qs);

  const items = data?.pages.flatMap((p) => p.items) ?? [];

  if (isIntegrationRequiredError(error)) {
    return (
      <EmptyState
        icon={Plug}
        title="Connect HubSpot to view leads"
        description="Leads are stored as HubSpot Contacts. Connect your HubSpot account from Studio > Integrations to start managing leads."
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

  const columns: EntityColumn<Lead>[] = [
    {
      key: "name",
      header: "Name",
      cell: (l) => <span className="font-medium text-foreground">{l.name}</span>,
    },
    {
      key: "company",
      header: "Company",
      cell: (l) => (
        <span className="text-muted-foreground">{l.company ?? "-"}</span>
      ),
    },
    {
      key: "status",
      header: "Status",
      sortKey: "status",
      cell: (l) => (
        <StatusBadge label={humanize(l.status)} tone={toneForLeadStatus(l.status)} />
      ),
    },
    {
      key: "source",
      header: "Source",
      cell: (l) => (
        <span className="text-muted-foreground">{humanize(l.source)}</span>
      ),
    },
    {
      key: "updated_at",
      header: "Updated",
      sortKey: "updated_at",
      cell: (l) => (
        <span className="text-muted-foreground">{formatDate(l.updated_at)}</span>
      ),
    },
  ];

  return (
    <EntityList<Lead>
      columns={columns}
      rows={items}
      getRowId={(l) => l.id}
      getRowHref={(l) => `/workspace/leads/${l.id}`}
      onRowClick={onRowClick}
      loading={isLoading}
      error={error}
      isAdmin={isAdmin}
      sort={{ sort: filters.sort, order: filters.order }}
      onSortChange={(next) => setFilters(next)}
      emptyState={
        <EmptyState
          icon={Target}
          title="No leads yet"
          description="Leads captured by the sales agent will show up here."
        />
      }
      mobileCardRenderer={(l) => (
        <div className="flex flex-col gap-2">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="text-sm font-medium text-foreground">{l.name}</div>
              {l.company ? (
                <div className="truncate text-xs text-muted-foreground">
                  {l.company}
                </div>
              ) : null}
            </div>
            <span className="text-[10px] text-muted-foreground">
              {formatDate(l.updated_at)}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <StatusBadge
              label={humanize(l.status)}
              tone={toneForLeadStatus(l.status)}
            />
            <span className="text-[11px] text-muted-foreground">
              {humanize(l.source)}
            </span>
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
