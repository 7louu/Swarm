import { ChatView } from "@/features/chat/components/chat-view";

// Entry point for /chat. Renders the empty-state composer. As soon as the user
// sends their first message, `ChatView` creates a session and navigates to
// /chat/[sessionId], making the URL the source of truth for the active chat.
export default function ChatPage() {
  return <ChatView sessionId={null} />;
}
