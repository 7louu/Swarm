"use client";

import { SessionsEdgeRail } from "@/features/chat/components/sessions-edge-rail";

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
