"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";

import { AdminPageShell } from "@/features/admin/components/admin-page-shell";
import { UserDetailDrawer } from "@/features/admin/components/user-detail-drawer";
import { UsersFilterBar } from "@/features/admin/components/users-filter-bar";
import { UsersKpiStrip } from "@/features/admin/components/users-kpi-strip";
import { UsersTable } from "@/features/admin/components/users-table";
import { useAdminUsersQuery } from "@/features/admin/queries";
import { useWorkspaceFilters } from "@/features/workspace/hooks/use-workspace-filters";
import { useAuth } from "@/hooks/use-auth";

function AdminUsersBody() {
  const { toQueryString } = useWorkspaceFilters();
  const searchParams = useSearchParams();
  const selectedId = searchParams.get("userId");
  const { user: viewer } = useAuth();

  const { data } = useAdminUsersQuery(toQueryString());

  const selectedUser = selectedId
    ? (data?.items.find((u) => u.id === selectedId) ?? null)
    : null;

  return (
    <>
      <div className="space-y-4">
        <UsersKpiStrip />
        <UsersFilterBar />
        <UsersTable />
      </div>
      <UserDetailDrawer
        user={selectedUser}
        viewerId={viewer?.id}
        viewerRole={viewer?.role}
      />
    </>
  );
}

export default function AdminUsersPage() {
  return (
    <AdminPageShell
      title="Users"
      subtitle="Search, promote, deactivate, and audit team members."
    >
      <Suspense fallback={null}>
        <AdminUsersBody />
      </Suspense>
    </AdminPageShell>
  );
}
