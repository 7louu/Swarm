import { Suspense } from "react";

import { AdminPageShell } from "@/features/admin/components/admin-page-shell";
import { AuditLogFeed } from "@/features/admin/components/audit-log-feed";
import { PrivilegedUsersList } from "@/features/admin/components/privileged-users-list";

export default function RolesPage() {
  return (
    <AdminPageShell
      title="Roles"
      subtitle="Promote and demote admins; review the audit log."
    >
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <Suspense fallback={null}>
          <PrivilegedUsersList />
        </Suspense>
        <Suspense fallback={null}>
          <AuditLogFeed />
        </Suspense>
      </div>
    </AdminPageShell>
  );
}
