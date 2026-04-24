"use client";

import { SessionsEdgeRail } from "@/features/chat/components/sessions-edge-rail";

// Chat shell. The old pinned ConversationSidebar is gone — sessions are now
// reached via the floating SessionsEdgeRail (drawer), the global command
// palette (Ctrl/Cmd+K, mounted in (app)/layout.tsx), or the Chat submenu on
// the dynamic island. That leaves the chat canvas as a single, centered
// column so the message list and the composer share identical edges.
export default function ChatLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="flex h-dvh w-full flex-col overflow-hidden bg-background pt-16 md:pt-20">
      <SessionsEdgeRail />
      <div className="min-h-0 flex-1">{children}</div>
    </div>
  );
}
