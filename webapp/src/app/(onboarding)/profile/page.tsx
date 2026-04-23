import { redirect } from "next/navigation";
import { fetchCurrentUserServer } from "@/lib/api-server";
import { ProfileForm } from "@/features/onboarding/components/profile-form";

export default async function OnboardingProfilePage() {
  const user = await fetchCurrentUserServer();
  if (!user) {
    redirect("/login?from=/profile");
  }
  return <ProfileForm initialUser={user} />;
}
