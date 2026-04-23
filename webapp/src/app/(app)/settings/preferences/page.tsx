import { fetchCurrentUserServer } from "@/lib/api-server";
import { PreferencesForm } from "@/features/settings/components/preferences-form";

export default async function PreferencesSettingsPage() {
  const user = await fetchCurrentUserServer();
  return <PreferencesForm initialUser={user} />;
}
