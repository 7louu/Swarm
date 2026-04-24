"use client";

import Link from "next/link";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { useAdminUsersQuery } from "@/features/admin/queries";
import { RoleBadge } from "@/features/admin/components/role-badge";
import type { AdminUser } from "@/features/admin/types";

function avatarUrl(user: AdminUser): string | undefined {
  if (!user.avatar_seed || !user.avatar_style) return undefined;
  return `https://api.dicebear.com/9.x/${user.avatar_style}/svg?seed=${encodeURIComponent(user.avatar_seed)}`;
}

function initials(user: AdminUser): string {
  const source = user.display_name || user.email;
  return source.slice(0, 2).toUpperCase();
}

export function PrivilegedUsersList() {
  const admins = useAdminUsersQuery("role=admin&page_size=100");
  const supers = useAdminUsersQuery("role=super_admin&page_size=100");

  const loading = admins.isLoading || supers.isLoading;
  const items: AdminUser[] = [
    ...(supers.data?.items ?? []),
    ...(admins.data?.items ?? []),
  ];

  return (
    <div className="rounded-lg border border-border/60 bg-card">
      <div className="flex items-center justify-between border-b border-border/60 px-4 py-3">
        <div>
          <h3 className="text-sm font-semibold">Privileged users</h3>
          <p className="text-xs text-muted-foreground">
            Promote and demote from the user detail panel.
          </p>
        </div>
        <Link
          href="/admin/users"
          className="text-xs font-medium text-primary hover:underline"
        >
          Manage users
        </Link>
      </div>
      {loading ? (
        <div className="space-y-2 p-4">
          <div className="h-12 animate-pulse rounded bg-muted/40" />
          <div className="h-12 animate-pulse rounded bg-muted/40" />
        </div>
      ) : items.length === 0 ? (
        <p className="px-4 py-6 text-center text-sm text-muted-foreground">
          No admins yet.
        </p>
      ) : (
        <ul className="divide-y divide-border/60">
          {items.map((user) => (
            <li
              key={user.id}
              className="flex items-center justify-between gap-3 px-4 py-3"
            >
              <Link
                href={`/admin/users?userId=${user.id}`}
                className="flex min-w-0 flex-1 items-center gap-3 hover:opacity-80"
              >
                <Avatar size="sm">
                  {avatarUrl(user) ? (
                    <AvatarImage src={avatarUrl(user)} alt={user.email} />
                  ) : null}
                  <AvatarFallback>{initials(user)}</AvatarFallback>
                </Avatar>
                <div className="min-w-0">
                  <div className="truncate text-sm font-medium">
                    {user.display_name || user.email.split("@")[0]}
                  </div>
                  <div className="truncate text-xs text-muted-foreground">
                    {user.email}
                  </div>
                </div>
              </Link>
              <RoleBadge role={user.role} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
