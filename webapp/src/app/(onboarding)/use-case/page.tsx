import { redirect } from "next/navigation";
import { fetchCurrentUserServer } from "@/lib/api-server";
import { UseCaseForm } from "@/features/onboarding/components/use-case-form";

export default async function UseCasePage() {
  const user = await fetchCurrentUserServer();
  if (!user) {
    redirect("/home");
  }
  return <UseCaseForm initialValue={user.primary_use_case} />;
}
