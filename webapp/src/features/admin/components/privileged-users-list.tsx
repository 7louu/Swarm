"use client";

import { useState } from "react";
import Link from "next/link";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ApiResponseError } from "@/lib/api";
import {
  useAdminUsersQuery,
  useUpdateAdminUserMutation,
} from "@/features/admin/queries";
import type { AdminUser } from "@/features/admin/types";
import { useAuth } from "@/hooks/use-auth";
import type { UserRole } from "@/types";
import { ShieldCheck, Crown } from "lucide-react";

function avatarUrl(user: AdminUser): string | undefined {
  if (!user.avatar_seed || !user.avatar_style) return undefined;
  return `https://api.dicebear.com/9.x/${user.avatar_style}/svg?seed=${encodeURIComponent(user.avatar_seed)}`;
}

function initials(user: AdminUser): string {
  const source = user.display_name || user.email;
  return source.slice(0, 2).toUpperCase();
}

const ROLE_LABELS: Record<UserRole, string> = {
  user: "User",
  admin: "Admin",
  super_admin: "Super admin",
};

interface RowProps {
  user: AdminUser;
  viewerId: string | undefined;
  viewerRole: UserRole | undefined;
  superAdminCount: number;
}

/**
 * Per-row inline role editor. We mirror the server's two guards client-side
 * (cannot self-demote, cannot demote the last super admin) so the dropdown
 * is disabled before the user even tries — avoids a confusing 400 round-trip.
 */
function PrivilegedUserRow({
  user,
  viewerId,
  viewerRole,
  superAdminCount,
}: RowProps) {
  const updateMutation = useUpdateAdminUserMutation(user.id);
  const [error, setError] = useState<string | null>(null);

  const isSuperAdminViewer = viewerRole === "super_admin";
  const isSelf = viewerId === user.id;
  const wouldRemoveLastSuper =
    user.role === "super_admin" && superAdminCount <= 1;
  const disabled =
    !isSuperAdminViewer ||
    isSelf ||
    wouldRemoveLastSuper ||
    updateMutation.isPending;

  const handleChange = async (next: UserRole) => {
    if (next === user.role) return;
    setError(null);
    try {
      await updateMutation.mutateAsync({ role: next });
    } catch (err) {
      const detail =
        err instanceof ApiResponseError
          ? err.data.detail || err.message
          : err instanceof Error
            ? err.message
            : "Update failed";
      setError(detail);
    }
  };

  return (
    <li className="flex items-center justify-between gap-3 px-4 py-3 transition-colors hover:bg-muted/30">
      <Link
        href={`/users?userId=${user.id}`}
        className="flex min-w-0 flex-1 items-center gap-3"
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
          {error ? (
            <div className="truncate text-[11px] text-destructive">{error}</div>
          ) : null}
        </div>
      </Link>
      <Select
        value={user.role}
        onValueChange={(v) => handleChange(v as UserRole)}
        disabled={disabled}
      >
        <SelectTrigger className="w-[140px]">
          <SelectValue>
            {(value: unknown) =>
              typeof value === "string"
                ? (ROLE_LABELS[value as UserRole] ?? value)
                : "Role"
            }
          </SelectValue>
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="user">User</SelectItem>
          <SelectItem value="admin">Admin</SelectItem>
          <SelectItem value="super_admin">Super admin</SelectItem>
        </SelectContent>
      </Select>
    </li>
  );
}

export function PrivilegedUsersList() {
  const admins = useAdminUsersQuery("role=admin&page_size=100");
  const supers = useAdminUsersQuery("role=super_admin&page_size=100");
  const { user: viewer } = useAuth();

  const loading = admins.isLoading || supers.isLoading;
  const adminItems = admins.data?.items ?? [];
  const superItems = supers.data?.items ?? [];
  const items: AdminUser[] = [...superItems, ...adminItems];

  return (
    <div className="rounded-lg border border-border/60 bg-card">
      <div className="grid grid-cols-2 divide-x divide-border/60 border-b border-border/60 text-center">
        <div className="px-4 py-3">
          <div className="flex items-center justify-center gap-1.5 text-xs text-muted-foreground">
            <Crown className="size-3.5" aria-hidden /> Super admins
          </div>
          <div className="mt-1 text-xl font-semibold tabular-nums">
            {supers.data?.total ?? superItems.length}
          </div>
        </div>
        <div className="px-4 py-3">
          <div className="flex items-center justify-center gap-1.5 text-xs text-muted-foreground">
            <ShieldCheck className="size-3.5" aria-hidden /> Admins
          </div>
          <div className="mt-1 text-xl font-semibold tabular-nums">
            {admins.data?.total ?? adminItems.length}
          </div>
        </div>
      </div>
      <div className="flex items-center justify-between border-b border-border/60 px-4 py-3">
        <div>
          <h3 className="text-sm font-semibold">Privileged users</h3>
          <p className="text-xs text-muted-foreground">
            Promote or demote inline. Changes are audit-logged.
          </p>
        </div>
        <Link
          href="/users"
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
        <div className="flex flex-col items-center gap-2 px-4 py-10 text-center">
          <ShieldCheck
            className="size-6 text-muted-foreground"
            aria-hidden
          />
          <p className="text-sm text-muted-foreground">
            No admins yet. Promote a user from the Users page.
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-border/60">
          {items.map((user) => (
            <PrivilegedUserRow
              key={user.id}
              user={user}
              viewerId={viewer?.id}
              viewerRole={viewer?.role}
              superAdminCount={superItems.length}
            />
          ))}
        </ul>
      )}
    </div>
  );
}
