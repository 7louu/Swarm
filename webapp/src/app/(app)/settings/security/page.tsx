import { fetchCurrentUserServer } from "@/lib/api-server";
import { SecurityForm } from "@/features/settings/components/security-form";

export default async function SecuritySettingsPage() {
  const user = await fetchCurrentUserServer();
  return <SecurityForm initialUser={user} />;
}
