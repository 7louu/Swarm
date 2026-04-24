import { ChatView } from "@/features/chat/components/chat-view";

interface Params {
  sessionId: string;
}

// Dynamic chat route — the URL segment drives which session is loaded. Deep
// links, back/forward navigation and new tabs all work because state lives in
// the URL, not in client memory.
export default async function ChatSessionPage({
  params,
}: {
  params: Promise<Params>;
}) {
  const { sessionId } = await params;
  return <ChatView sessionId={sessionId} />;
}
