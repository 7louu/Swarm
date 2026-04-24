import {
  AdminPageShell,
  AdminPlaceholder,
} from "@/features/admin/components/admin-page-shell";

export default function RolesPage() {
  return (
    <AdminPageShell
      title="Roles"
      subtitle="Promote and demote admins; review the audit log."
    >
      <AdminPlaceholder
        title="Role management coming soon"
        description="Admins list, promotion controls, and audit log land in ticket F6."
      />
    </AdminPageShell>
  );
}
