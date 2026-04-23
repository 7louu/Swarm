import { fetchCurrentUserServer } from "@/lib/api-server";
import { ProfileForm } from "@/features/onboarding/components/profile-form";

export default async function OnboardingProfilePage() {
  const user = await fetchCurrentUserServer();
  // Proxy guarantees auth. Never redirect on null — if the SSR /me call fails
  // transiently the form still works via client-side API calls.
  return <ProfileForm initialUser={user} />;
}
