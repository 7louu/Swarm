"use client";

import { Layers, Plug } from "lucide-react";
import Link from "next/link";

import {
  EntityList,
  type EntityColumn,
} from "@/features/workspace/components/entity-list";
import { EmptyState } from "@/features/workspace/components/empty-state";
import { Button } from "@/components/ui/button";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import {
  formatDate,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { useProjectsQuery } from "@/features/projects/queries";
import type { Project } from "@/types/workspace";

export const projectFilterConfigs: never[] = [];

interface ProjectsTableProps {
  onRowClick?: (project: Project) => void;
  cloudId?: string;
}

function isIntegrationRequiredError(err: unknown): boolean {
  if (!err || typeof err !== "object") return false;
  const e = err as { status?: number; data?: { detail?: { error?: string } } };
  return e.status === 409 && e.data?.detail?.error === "integration_required";
}

export function ProjectsTable({ onRowClick, cloudId }: ProjectsTableProps = {}) {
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
  } = useProjectsQuery(qs, cloudId);

  const items = data?.pages.flatMap((p) => p.items) ?? [];

  if (isIntegrationRequiredError(error)) {
    return (
      <EmptyState
        icon={Plug}
        title="Connect Atlassian to view projects"
        description="Projects are stored in Jira. Connect your Atlassian account from Studio > Integrations to start managing projects."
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

  const columns: EntityColumn<Project>[] = [
    {
      key: "key",
      header: "Key",
      cell: (p) => (
        <span className="font-mono text-xs text-muted-foreground">{p.key}</span>
      ),
    },
    {
      key: "name",
      header: "Name",
      cell: (p) => <span className="font-medium text-foreground">{p.name}</span>,
    },
    {
      key: "lead",
      header: "Lead",
      cell: (p) => (
        <span className="text-muted-foreground">
          {p.lead?.display_name ?? "-"}
        </span>
      ),
    },
    {
      key: "updated_at",
      header: "Updated",
      cell: (p) => (
        <span className="text-muted-foreground">{formatDate(p.updated_at)}</span>
      ),
    },
  ];

  return (
    <EntityList<Project>
      columns={columns}
      rows={items}
      getRowId={(p) => p.id}
      getRowHref={(p) => `/workspace/projects/${p.key}`}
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
          description="Projects created in Jira (or via the PM agent) will appear here."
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
            <span className="font-mono text-[11px] text-muted-foreground">
              {p.key}
            </span>
            {p.lead?.display_name ? (
              <span className="text-[11px] text-muted-foreground">
                {p.lead.display_name}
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
