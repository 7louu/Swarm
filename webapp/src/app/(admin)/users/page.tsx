import {
  AdminPageShell,
  AdminPlaceholder,
} from "@/features/admin/components/admin-page-shell";

export default function AdminUsersPage() {
  return (
    <AdminPageShell
      title="Users"
      subtitle="Invite, promote, deactivate, and audit team members."
    >
      <AdminPlaceholder
        title="User management coming soon"
        description="The searchable user table with role controls lands in ticket F3."
      />
    </AdminPageShell>
  );
}
