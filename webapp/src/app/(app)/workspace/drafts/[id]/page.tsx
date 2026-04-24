"use client";

import { use } from "react";

import { DraftDetail } from "@/features/drafts/components/draft-detail";

export default function DraftDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  return <DraftDetail id={id} />;
}
