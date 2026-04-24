"use client";

import { use } from "react";

import { LeadDetail } from "@/features/leads/components/lead-detail";

export default function LeadDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  return <LeadDetail id={id} />;
}
