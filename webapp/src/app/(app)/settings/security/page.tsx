import { redirect } from "next/navigation";
import { fetchCurrentUserServer } from "@/lib/api-server";
import { SecurityForm } from "@/features/settings/components/security-form";

export default async function SecuritySettingsPage() {
  const user = await fetchCurrentUserServer();
  if (!user) {
    redirect("/login");
  }
  return <SecurityForm initialUser={user} />;
}
