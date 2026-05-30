"use client";

import { useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { ChatView } from "@/features/chat/components/chat-view";
import { useDraftQuery } from "@/features/drafts/queries";

export default function ChatPage() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const publishDraftId = searchParams.get("publishDraft");

  const draftQuery = useDraftQuery(publishDraftId);
  const draft = draftQuery.data;

  let initialComposerValue: string | undefined;
  if (draft && draft.status === "approved" && draft.platform === "linkedin") {
    const label = draft.content.slice(0, 60).trim();
    const ellipsis = draft.content.length > 60 ? "..." : "";
    initialComposerValue = `Publish my approved LinkedIn draft "${label}${ellipsis}" to LinkedIn`;
  }

  useEffect(() => {
    if (publishDraftId && !draftQuery.isPending) {
      router.replace("/chat", { scroll: false });
    }
  }, [publishDraftId, draftQuery.isPending, router]);

  return <ChatView sessionId={null} initialComposerValue={initialComposerValue} />;
}
