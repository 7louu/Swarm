"use client";

import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";
import { withTransferMarkers } from "../lib/message-utils";
import type { AgentName } from "@/types";
import type { ChatViewMessage } from "../types";
import { AssistantMessage } from "./assistant-message";
import { TransferIndicator } from "./transfer-indicator";
import { TypingIndicator } from "./typing-indicator";
import { UserMessage } from "./user-message";

interface MessageListProps {
  messages: readonly ChatViewMessage[];
  isAgentTyping: boolean;
  typingAgent: AgentName | null;
  className?: string;
}

export function MessageList({
  messages,
  isAgentTyping,
  typingAgent,
  className,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, isAgentTyping]);

  const stream = withTransferMarkers(messages);

  return (
    <div className={cn("flex flex-col gap-4 px-4 py-6 md:px-8", className)}>
      {stream.map((item) => {
        if (item.kind === "transfer") {
          return (
            <TransferIndicator key={item.id} from={item.from} to={item.to} />
          );
        }
        if (item.type === "user") {
          return <UserMessage key={item.id} message={item} />;
        }
        return <AssistantMessage key={item.id} message={item} />;
      })}
      {isAgentTyping ? <TypingIndicator agent={typingAgent} /> : null}
      <div ref={bottomRef} aria-hidden="true" />
    </div>
  );
}
