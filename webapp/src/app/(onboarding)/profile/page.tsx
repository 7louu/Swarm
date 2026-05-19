import { fetchCurrentUserServer } from "@/lib/api-server";
import { ProfileForm } from "@/features/onboarding/components/profile-form";

export default async function OnboardingProfilePage() {
  const user = await fetchCurrentUserServer();
  return <ProfileForm initialUser={user} />;
}
