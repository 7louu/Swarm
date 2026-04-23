import { redirect } from "next/navigation";
import { fetchCurrentUserServer } from "@/lib/api-server";
import { PreferencesForm } from "@/features/settings/components/preferences-form";

export default async function PreferencesSettingsPage() {
  const user = await fetchCurrentUserServer();
  if (!user) {
    redirect("/login");
  }
  return <PreferencesForm initialUser={user} />;
}
