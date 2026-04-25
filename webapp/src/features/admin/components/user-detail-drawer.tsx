"use client";

import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import { ApiResponseError } from "@/lib/api";
import type { UserRole } from "@/types";

import { RoleBadge } from "@/features/admin/components/role-badge";
import { UserStatusPill } from "@/features/admin/components/user-status-pill";
import {
  useResendAdminVerificationMutation,
  useRestoreAdminUserMutation,
  useSoftDeleteAdminUserMutation,
  useUpdateAdminUserMutation,
} from "@/features/admin/queries";
import type { AdminUser } from "@/features/admin/types";
import { formatDate } from "@/features/workspace/lib/utils";

interface UserDetailDrawerProps {
  user: AdminUser | null;
  /** Current viewer — used to enforce self-mutation guards. */
  viewerId: string | undefined;
  viewerRole: UserRole | undefined;
}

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

function describeError(err: unknown): string {
  if (err instanceof ApiResponseError) {
    return err.data.detail || err.message;
  }
  if (err instanceof Error) return err.message;
  return "Something went wrong.";
}

export function UserDetailDrawer({
  user,
  viewerId,
  viewerRole,
}: UserDetailDrawerProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const open = Boolean(user);

  const [resendState, setResendState] = useState<string | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const updateMutation = useUpdateAdminUserMutation(user?.id ?? "");
  const resendMutation = useResendAdminVerificationMutation(user?.id ?? "");
  const deleteMutation = useSoftDeleteAdminUserMutation(user?.id ?? "");
  const restoreMutation = useRestoreAdminUserMutation(user?.id ?? "");

  const closeDrawer = (isOpen: boolean) => {
    if (isOpen) return;
    const params = new URLSearchParams(searchParams.toString());
    params.delete("userId");
    const qs = params.toString();
    router.replace(qs ? `?${qs}` : "?", { scroll: false });
  };

  if (!user) {
    return (
      <Sheet open={false} onOpenChange={closeDrawer}>
        <SheetContent className="sm:max-w-md" />
      </Sheet>
    );
  }

  const isSelf = viewerId === user.id;
  const isSuperAdmin = viewerRole === "super_admin";
  const isDeleted = Boolean(user.deleted_at);
  const roleDisabled = !isSuperAdmin || isSelf || isDeleted;
  const activeDisabled = isSelf || isDeleted;

  const handleRoleChange = async (next: UserRole) => {
    if (next === user.role) return;
    setError(null);
    try {
      await updateMutation.mutateAsync({ role: next });
    } catch (err) {
      setError(describeError(err));
    }
  };

  const handleActiveChange = async (next: boolean) => {
    if (next === user.is_active) return;
    setError(null);
    try {
      await updateMutation.mutateAsync({ is_active: next });
    } catch (err) {
      setError(describeError(err));
    }
  };

  const handleResend = async () => {
    setError(null);
    setResendState(null);
    try {
      await resendMutation.mutateAsync();
      setResendState("Verification email sent.");
    } catch (err) {
      setError(describeError(err));
    }
  };

  const handleDelete = async () => {
    setError(null);
    try {
      await deleteMutation.mutateAsync();
      setDeleteOpen(false);
      closeDrawer(false);
    } catch (err) {
      setError(describeError(err));
    }
  };

  const handleRestore = async () => {
    setError(null);
    try {
      await restoreMutation.mutateAsync();
    } catch (err) {
      setError(describeError(err));
    }
  };

  return (
    <Sheet open={open} onOpenChange={closeDrawer}>
      <SheetContent className="flex w-full flex-col gap-0 sm:max-w-md">
        <SheetHeader className="border-b border-border/60">
          <div className="flex items-center gap-3">
            <Avatar size="lg">
              {avatarUrl(user) ? (
                <AvatarImage src={avatarUrl(user)} alt={user.email} />
              ) : null}
              <AvatarFallback>{initials(user)}</AvatarFallback>
            </Avatar>
            <div className="min-w-0">
              <SheetTitle className="truncate text-left">
                {user.display_name || user.email.split("@")[0]}
              </SheetTitle>
              <SheetDescription className="truncate text-left">
                {user.email}
              </SheetDescription>
            </div>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            <RoleBadge role={user.role} />
            <UserStatusPill
              isActive={user.is_active}
              emailVerified={user.email_verified}
              deletedAt={user.deleted_at}
            />
            <span className="text-[11px] text-muted-foreground">
              Joined {formatDate(user.created_at)}
            </span>
          </div>
        </SheetHeader>

        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5">
          <section className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Access
            </h3>

            <div className="flex items-center justify-between gap-3 rounded-md border border-border/60 p-3">
              <div>
                <div className="text-sm font-medium">Role</div>
                <p className="text-xs text-muted-foreground">
                  {isSuperAdmin
                    ? "Changing a role is logged in the audit trail."
                    : "Only super admins can change roles."}
                </p>
              </div>
              <Select
                value={user.role}
                onValueChange={(v) => handleRoleChange(v as UserRole)}
                disabled={roleDisabled || updateMutation.isPending}
              >
                <SelectTrigger className="w-[150px]">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="user">User</SelectItem>
                  <SelectItem value="admin">Admin</SelectItem>
                  <SelectItem value="super_admin">Super admin</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="flex items-center justify-between gap-3 rounded-md border border-border/60 p-3">
              <div>
                <div className="text-sm font-medium">Active</div>
                <p className="text-xs text-muted-foreground">
                  Inactive users cannot sign in.
                </p>
              </div>
              <Switch
                checked={user.is_active}
                onCheckedChange={(v) => handleActiveChange(Boolean(v))}
                disabled={activeDisabled || updateMutation.isPending}
              />
            </div>
          </section>

          <section className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Actions
            </h3>
            <div className="flex flex-col gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={handleResend}
                disabled={user.email_verified || resendMutation.isPending}
              >
                {user.email_verified
                  ? "Email already verified"
                  : resendMutation.isPending
                    ? "Sending..."
                    : "Resend verification email"}
              </Button>
              {resendState ? (
                <p className="text-xs text-emerald-600 dark:text-emerald-400">
                  {resendState}
                </p>
              ) : null}
            </div>
          </section>

          {isSuperAdmin ? (
            user.deleted_at ? (
              <section className="space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                  Restore
                </h3>
                <div className="rounded-md border border-emerald-500/40 p-3">
                  <div className="text-sm font-medium">Restore user</div>
                  <p className="mb-3 text-xs text-muted-foreground">
                    Clears the soft-delete and reactivates the account so the
                    user can sign in again.
                  </p>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={handleRestore}
                    disabled={restoreMutation.isPending}
                  >
                    {restoreMutation.isPending ? "Restoring..." : "Restore user"}
                  </Button>
                </div>
              </section>
            ) : (
              <section className="space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-destructive">
                  Danger zone
                </h3>
                <div className="rounded-md border border-destructive/40 p-3">
                  <div className="text-sm font-medium">Delete user</div>
                  <p className="mb-3 text-xs text-muted-foreground">
                    Soft-deletes the account. The user will no longer appear in
                    listings and cannot sign in.
                  </p>
                  <Button
                    type="button"
                    variant="destructive"
                    size="sm"
                    disabled={isSelf}
                    onClick={() => setDeleteOpen(true)}
                  >
                    Delete user
                  </Button>
                  {isSelf ? (
                    <p className="mt-2 text-[11px] text-muted-foreground">
                      You cannot delete your own account.
                    </p>
                  ) : null}
                </div>
              </section>
            )
          ) : null}

          {error ? (
            <p className="text-sm text-destructive" role="alert">
              {error}
            </p>
          ) : null}
        </div>

        <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Delete {user.email}?</DialogTitle>
              <DialogDescription>
                This is a soft delete. The account can be restored by a super
                admin via the database if needed.
              </DialogDescription>
            </DialogHeader>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setDeleteOpen(false)}
              >
                Cancel
              </Button>
              <Button
                type="button"
                variant="destructive"
                onClick={handleDelete}
                disabled={deleteMutation.isPending}
              >
                {deleteMutation.isPending ? "Deleting..." : "Delete user"}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </SheetContent>
    </Sheet>
  );
}
