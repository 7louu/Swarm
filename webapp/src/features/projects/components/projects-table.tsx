"use client";

import { Layers } from "lucide-react";

import {
  EntityList,
  type EntityColumn,
} from "@/features/workspace/components/entity-list";
import { EmptyState } from "@/features/workspace/components/empty-state";
import { PaginationBar } from "@/features/workspace/components/pagination-bar";
import {
  StatusBadge,
  toneForProjectStatus,
} from "@/features/workspace/components/status-badge";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import {
  formatDate,
  humanize,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { useProjectsQuery } from "@/features/projects/queries";
import type { Project } from "@/types/workspace";

const PROJECT_STATUSES = ["active", "on_hold", "completed", "archived"];

export const projectFilterConfigs = [
  {
    key: "status" as const,
    label: "Status",
    options: PROJECT_STATUSES.map((v) => ({ value: v, label: humanize(v) })),
  },
];

interface ProjectsTableProps {
  onRowClick?: (project: Project) => void;
}

export function ProjectsTable({ onRowClick }: ProjectsTableProps = {}) {
  const { filters, toQueryString, setFilters } = useWorkspaceFilters();
  const qs = toQueryString();
  const { user } = useAuth();
  const isAdmin = isAdminRole(user?.role);

  const { data, isLoading, error } = useProjectsQuery(qs);

  const columns: EntityColumn<Project>[] = [
    {
      key: "name",
      header: "Name",
      sortKey: "name",
      cell: (p) => <span className="font-medium text-foreground">{p.name}</span>,
    },
    {
      key: "status",
      header: "Status",
      sortKey: "status",
      cell: (p) => (
        <StatusBadge
          label={humanize(p.status)}
          tone={toneForProjectStatus(p.status)}
        />
      ),
    },
    {
      key: "tasks",
      header: "Tasks",
      align: "right",
      cell: (p) => (
        <span className="tabular-nums text-muted-foreground">
          {p.task_count}
        </span>
      ),
    },
    {
      key: "owner",
      header: "Owner",
      adminOnly: true,
      cell: (p) => (
        <span className="text-muted-foreground">
          {p.owner?.display_name ?? p.owner?.email ?? "-"}
        </span>
      ),
    },
    {
      key: "updated_at",
      header: "Updated",
      sortKey: "updated_at",
      cell: (p) => (
        <span className="text-muted-foreground">{formatDate(p.updated_at)}</span>
      ),
    },
  ];

  return (
    <EntityList<Project>
      columns={columns}
      rows={data?.items}
      getRowId={(p) => p.id}
      getRowHref={(p) => `/workspace/projects/${p.id}`}
      onRowClick={onRowClick}
      loading={isLoading}
      error={error}
      isAdmin={isAdmin}
      sort={{ sort: filters.sort, order: filters.order }}
      onSortChange={(next) => setFilters(next)}
      emptyState={
        <EmptyState
          icon={Layers}
          title="No projects yet"
          description="Projects created via the PM agent will appear here."
        />
      }
      mobileCardRenderer={(p) => (
        <div className="flex flex-col gap-2">
          <div className="flex items-start justify-between gap-3">
            <span className="text-sm font-medium text-foreground">{p.name}</span>
            <span className="text-[10px] text-muted-foreground">
              {formatDate(p.updated_at)}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <StatusBadge
              label={humanize(p.status)}
              tone={toneForProjectStatus(p.status)}
            />
            <span className="text-[11px] text-muted-foreground">
              {p.task_count} tasks
            </span>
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
