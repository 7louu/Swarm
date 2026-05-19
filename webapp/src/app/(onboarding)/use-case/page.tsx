import { fetchCurrentUserServer } from "@/lib/api-server";
import { UseCaseForm } from "@/features/onboarding/components/use-case-form";

export default async function UseCasePage() {
  const user = await fetchCurrentUserServer();
  return <UseCaseForm initialValue={user?.primary_use_case ?? null} />;
}
