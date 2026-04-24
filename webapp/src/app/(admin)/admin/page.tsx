import {
  AdminPageShell,
  AdminPlaceholder,
} from "@/features/admin/components/admin-page-shell";

export default function AdminDashboardPage() {
  return (
    <AdminPageShell
      title="Overview"
      subtitle="Platform-wide usage and team activity."
    >
      <AdminPlaceholder
        title="Analytics coming soon"
        description="Message volume, agent usage, and tool-call metrics will land in ticket F4."
      />
    </AdminPageShell>
  );
}
