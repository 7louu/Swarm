"use client";

import { useEffect, useRef } from "react";
import { AnimatePresence, motion } from "framer-motion";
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
  onRetryMessage?: (message: ChatViewMessage) => void;
}

const messageVariants = {
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0 },
};

const messageTransition = { duration: 0.2, ease: "easeOut" } as const;

export function MessageList({
  messages,
  isAgentTyping,
  typingAgent,
  className,
  onRetryMessage,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, isAgentTyping]);

  const stream = withTransferMarkers(messages);

  return (
    <div className={cn("flex flex-col gap-4 py-6", className)}>
      <AnimatePresence initial={false}>
        {stream.map((item) => {
          if (item.kind === "transfer") {
            return (
              <motion.div key={item.id} variants={messageVariants} initial="initial" animate="animate" transition={messageTransition}>
                <TransferIndicator from={item.from} to={item.to} />
              </motion.div>
            );
          }
          if (item.type === "user") {
            return (
              <motion.div key={item.id} variants={messageVariants} initial="initial" animate="animate" transition={messageTransition}>
                <UserMessage
                  message={item}
                  onRetry={onRetryMessage ? () => onRetryMessage(item) : undefined}
                />
              </motion.div>
            );
          }
          return (
              <motion.div key={item.id} variants={messageVariants} initial="initial" animate="animate" transition={messageTransition}>
              <AssistantMessage message={item} />
            </motion.div>
          );
        })}
        {isAgentTyping ? (
          <motion.div
            key="typing-indicator"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0, transition: { duration: 0.15, ease: "easeOut" } }}
            exit={{ opacity: 0, y: 4, transition: { duration: 0.1 } }}
          >
            <TypingIndicator agent={typingAgent} />
          </motion.div>
        ) : null}
      </AnimatePresence>
      <div ref={bottomRef} aria-hidden="true" />
    </div>
  );
}
