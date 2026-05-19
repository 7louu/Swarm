import { ChatView } from "@/features/chat/components/chat-view";

interface Params {
  sessionId: string;
}

export default async function ChatSessionPage({
  params,
}: {
  params: Promise<Params>;
}) {
  const { sessionId } = await params;
  return <ChatView sessionId={sessionId} />;
}
