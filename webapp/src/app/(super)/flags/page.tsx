import {
  AdminPageShell,
  AdminPlaceholder,
} from "@/features/admin/components/admin-page-shell";

export default function FeatureFlagsPage() {
  return (
    <AdminPageShell
      title="Feature flags"
      subtitle="Disable individual agents platform-wide. Router replies with an unavailable message while off."
    >
      <AdminPlaceholder
        title="Agent toggle grid coming soon"
        description="The persona-card toggle grid lands in ticket F5."
      />
    </AdminPageShell>
  );
}
