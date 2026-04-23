import { redirect } from "next/navigation";
import { fetchCurrentUserServer } from "@/lib/api-server";
import { ProfileSettingsForm } from "@/features/settings/components/profile-settings-form";

export default async function ProfileSettingsPage() {
  const user = await fetchCurrentUserServer();
  if (!user) {
    redirect("/login");
  }
  return <ProfileSettingsForm initialUser={user} />;
}
