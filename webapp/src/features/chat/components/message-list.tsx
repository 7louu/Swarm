"use client";

import { useEffect, useRef } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { cn } from "@/lib/utils";
import type { ToolCallEntry, TrailEntry } from "@/types";
import type { ChatViewMessage } from "../types";
import type { ChatStreamPhase } from "../queries";
import { AssistantMessage } from "./assistant-message";
import { ThinkingTrace } from "./thinking-trace";
import { UserMessage } from "./user-message";

interface MessageListProps {
  messages: readonly ChatViewMessage[];
  phase: ChatStreamPhase;
  liveTrail: readonly TrailEntry[];
  liveToolCalls: readonly ToolCallEntry[];
  onCancel?: () => void;
  className?: string;
  onRetryMessage?: (message: ChatViewMessage) => void;
  onEditMessage?: (content: string) => void;
}

const messageVariants = {
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0 },
};

const messageTransition = { duration: 0.2, ease: "easeOut" } as const;

export function MessageList({
  messages,
  phase,
  liveTrail,
  liveToolCalls,
  onCancel,
  className,
  onRetryMessage,
  onEditMessage,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);
  const traceVisible =
    phase.status === "sending" ||
    phase.status === "thinking" ||
    phase.status === "agent_active" ||
    phase.status === "slow";

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, traceVisible, phase.status]);

  return (
    <div className={cn("flex flex-col gap-4 py-6", className)}>
      <AnimatePresence initial={false}>
        {messages.map((item) => {
          if (item.type === "user") {
            return (
              <motion.div key={item.id} variants={messageVariants} initial="initial" animate="animate" transition={messageTransition}>
                <UserMessage
                  message={item}
                  onRetry={onRetryMessage ? () => onRetryMessage(item) : undefined}
                  onEdit={onEditMessage}
                />
              </motion.div>
            );
          }
          // Suppress empty assistant bubbles. A non-provisional assistant
          // message with no content is a leaked tool/handoff payload that
          // got sanitized away — rendering an empty bubble would look like
          // a broken response. Provisional bubbles are kept (they fill via
          // streaming_content) and disabled-agent bubbles are kept (they
          // render an "Unavailable" state regardless of content).
          const hasContent =
            item.content.trim().length > 0 ||
            (item.streaming_content?.length ?? 0) > 0;
          if (!hasContent && !item.provisional && !item.disabled_agent) {
            return null;
          }
          return (
            <motion.div key={item.id} variants={messageVariants} initial="initial" animate="animate" transition={messageTransition}>
              <AssistantMessage message={item} />
            </motion.div>
          );
        })}
        {traceVisible ? (
          <div className="flex gap-3">
            <div className="w-8 shrink-0" aria-hidden="true" />
            <div className="flex min-w-0 flex-1">
              <ThinkingTrace
                key="thinking-trace"
                phase={phase}
                trail={liveTrail}
                toolCalls={liveToolCalls}
                onCancel={onCancel}
                className="flex-1"
              />
            </div>
          </div>
        ) : null}
      </AnimatePresence>
      <div ref={bottomRef} aria-hidden="true" />
    </div>
  );
}
