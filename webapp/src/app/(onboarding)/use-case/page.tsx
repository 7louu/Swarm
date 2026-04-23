import { fetchCurrentUserServer } from "@/lib/api-server";
import { UseCaseForm } from "@/features/onboarding/components/use-case-form";

export default async function UseCasePage() {
  const user = await fetchCurrentUserServer();
  // Proxy guarantees auth. Never redirect on null — form works client-side.
  return <UseCaseForm initialValue={user?.primary_use_case ?? null} />;
}
