"use client";

import { useRouter, useSearchParams } from "next/navigation";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import {
  EntityList,
  type EntityColumn,
} from "@/features/workspace/components/entity-list";
import { EmptyState } from "@/features/workspace/components/empty-state";
import { PaginationBar } from "@/features/workspace/components/pagination-bar";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import { formatDate } from "@/features/workspace/lib/utils";
import { useAdminUsersQuery } from "@/features/admin/queries";
import type { AdminUser } from "@/features/admin/types";
import { RoleBadge } from "@/features/admin/components/role-badge";
import { UserStatusPill } from "@/features/admin/components/user-status-pill";
import { Users as UsersIcon } from "lucide-react";

function avatarUrl(user: AdminUser): string | undefined {
  if (!user.avatar_seed || !user.avatar_style) return undefined;
  return `https://api.dicebear.com/9.x/${user.avatar_style}/svg?seed=${encodeURIComponent(
    user.avatar_seed,
  )}`;
}

function initials(user: AdminUser): string {
  const source = user.display_name || user.email;
  return source.slice(0, 2).toUpperCase();
}

export function UsersTable() {
  const { filters, toQueryString, setFilters } = useWorkspaceFilters();
  const qs = toQueryString();
  const router = useRouter();
  const searchParams = useSearchParams();

  const { data, isLoading, error } = useAdminUsersQuery(qs);

  const openDrawer = (user: AdminUser) => {
    const params = new URLSearchParams(searchParams.toString());
    params.set("userId", user.id);
    router.replace(`?${params.toString()}`, { scroll: false });
  };

  const columns: EntityColumn<AdminUser>[] = [
    {
      key: "user",
      header: "User",
      cell: (u) => (
        <div className="flex items-center gap-3">
          <Avatar size="sm">
            {avatarUrl(u) ? (
              <AvatarImage src={avatarUrl(u)} alt={u.email} />
            ) : null}
            <AvatarFallback>{initials(u)}</AvatarFallback>
          </Avatar>
          <div className="min-w-0">
            <div className="truncate text-sm font-medium text-foreground">
              {u.display_name || u.email.split("@")[0]}
            </div>
            <div className="truncate text-xs text-muted-foreground">
              {u.email}
            </div>
          </div>
        </div>
      ),
      className: "max-w-[320px]",
    },
    {
      key: "role",
      header: "Role",
      sortKey: "role",
      cell: (u) => <RoleBadge role={u.role} />,
    },
    {
      key: "status",
      header: "Status",
      cell: (u) => (
        <div className="flex flex-col gap-0.5">
          <UserStatusPill
            isActive={u.is_active}
            emailVerified={u.email_verified}
            deletedAt={u.deleted_at}
          />
          {u.deleted_at ? (
            <span className="text-[10px] text-muted-foreground">
              Deleted {formatDate(u.deleted_at)}
            </span>
          ) : null}
        </div>
      ),
    },
    {
      key: "auth_provider",
      header: "Sign-in",
      cell: (u) => (
        <span className="text-xs text-muted-foreground capitalize">
          {u.auth_provider}
        </span>
      ),
    },
    {
      key: "last_seen_at",
      header: "Last seen",
      sortKey: "last_seen_at",
      cell: (u) => (
        <span className="text-muted-foreground">
          {formatDate(u.last_seen_at)}
        </span>
      ),
    },
    {
      key: "created_at",
      header: "Joined",
      sortKey: "created_at",
      cell: (u) => (
        <span className="text-muted-foreground">{formatDate(u.created_at)}</span>
      ),
    },
  ];

  return (
    <EntityList<AdminUser>
      columns={columns}
      rows={data?.items}
      getRowId={(u) => u.id}
      getRowHref={(u) => {
        const params = new URLSearchParams(searchParams.toString());
        params.set("userId", u.id);
        return `?${params.toString()}`;
      }}
      onRowClick={openDrawer}
      loading={isLoading}
      error={error}
      isAdmin
      sort={{ sort: filters.sort, order: filters.order }}
      onSortChange={(next) => setFilters(next)}
      emptyState={
        <EmptyState
          icon={UsersIcon}
          title="No users match your filters"
          description="Try broadening the search or clearing role/status filters."
        />
      }
      mobileCardRenderer={(u) => (
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-3">
            <Avatar size="sm">
              {avatarUrl(u) ? (
                <AvatarImage src={avatarUrl(u)} alt={u.email} />
              ) : null}
              <AvatarFallback>{initials(u)}</AvatarFallback>
            </Avatar>
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-medium">
                {u.display_name || u.email.split("@")[0]}
              </div>
              <div className="truncate text-xs text-muted-foreground">
                {u.email}
              </div>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <RoleBadge role={u.role} />
            <UserStatusPill
              isActive={u.is_active}
              emailVerified={u.email_verified}
              deletedAt={u.deleted_at}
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
