"use client";

import { useMemo, useRef, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { ScrollArea } from "@/components/ui/scroll-area";
import { EmptyState } from "@/features/chat/components/empty-state";
import { HitlPromptBubble } from "@/features/chat/components/hitl-prompt-bubble";
import { MessageComposer } from "@/features/chat/components/message-composer";
import type { MessageComposerHandle } from "@/features/chat/components/message-composer";
import { MessageList } from "@/features/chat/components/message-list";
import { ThinkingStrip } from "@/features/chat/components/thinking-strip";
import { normalizeAgentName } from "@/features/chat/lib/message-utils";
import {
  cancelWsStream,
  chatKeys,
  historyToViewMessages,
  useCreateSessionMutation,
  useHistoryQuery,
  useResumeMutation,
  useSendMessageMutation,
  useStreamPhase,
} from "@/features/chat/queries";
import type { ChatStreamPhase } from "@/features/chat/queries";
import type { AgentName, ChatHistoryResponse } from "@/types";
import type { ChatViewMessage } from "@/features/chat/types";
import { useSkillsQuery } from "@/features/studio/queries";
import { closeSessionWs, sendDismiss } from "@/features/chat/lib/ws";

interface ChatViewProps {
  sessionId: string | null;
}

export function ChatView({ sessionId }: ChatViewProps) {
  const router = useRouter();
  const qc = useQueryClient();
  const historyQuery = useHistoryQuery(sessionId);
  const createSession = useCreateSessionMutation();
  const sendMessage = useSendMessageMutation();
  const resumeMessage = useResumeMutation();
  const streamPhaseQuery = useStreamPhase(sessionId);
  const streamPhase = streamPhaseQuery.data ?? { status: "idle" as const };
  const skillsQuery = useSkillsQuery();
  const skills = skillsQuery.data?.skills ?? [];

  const composerRef = useRef<MessageComposerHandle>(null);

  const viewMessages = useMemo(
    () => historyToViewMessages(historyQuery.data),
    [historyQuery.data]
  );

  const currentAgent: AgentName | null = useMemo(() => {
    if (historyQuery.data?.current_agent) {
      return normalizeAgentName(historyQuery.data.current_agent);
    }
    for (let i = viewMessages.length - 1; i >= 0; i--) {
      const m = viewMessages[i];
      if (m.type === "assistant" && m.agent_name) return m.agent_name;
    }
    return null;
  }, [historyQuery.data, viewMessages]);

  useEffect(() => {
    if (sessionId) {
      composerRef.current?.focus();
    }
  }, [sessionId]);

  // Close the WebSocket when the user navigates away from this session or
  // switches to a different session. The pool keeps the connection alive
  // across turns on the same page, but there is no reason to hold it open
  // once this component unmounts or the active session changes.
  useEffect(() => {
    if (!sessionId) return;
    return () => {
      closeSessionWs(sessionId);
    };
  }, [sessionId]);

  // Hydrate the stream phase to "interrupted" on first load if the session
  // has a pending HITL interrupt persisted in the checkpointer. This makes
  // the HitlPromptBubble auto-surface after a hard refresh / route switch.
  // Skip if the phase is already "interrupted" or if a turn is in flight.
  const pendingInterrupt = historyQuery.data?.pending_interrupt;
  useEffect(() => {
    if (!sessionId) return;
    if (!pendingInterrupt) return;
    if (
      streamPhase.status === "interrupted" ||
      streamPhase.status === "sending" ||
      streamPhase.status === "thinking" ||
      streamPhase.status === "agent_active"
    ) {
      return;
    }
    qc.setQueryData<ChatStreamPhase>(chatKeys.streamPhase(sessionId), {
      status: "interrupted",
      question: pendingInterrupt.question,
      hop: pendingInterrupt.hop ?? null,
    });
  }, [sessionId, pendingInterrupt, streamPhase.status, qc]);

  const handleSubmit = async (message: string) => {
    let activeId = sessionId;
    if (!activeId) {
      const session = await createSession.mutateAsync(undefined);
      activeId = session.session_id;
      router.push(`/chat/${activeId}`);
    }
    sendMessage.mutate({ sessionId: activeId, message });
  };

  const handleSuggestion = (prompt: string) => {
    composerRef.current?.setValue(prompt);
    composerRef.current?.focus();
  };

  const handleRetryMessage = useCallback(
    (failed: ChatViewMessage) => {
      if (!sessionId || (failed.status !== "failed" && failed.status !== "cancelled")) return;
      // Drop the failed bubble from the cache; the mutation will re-insert a
      // fresh optimistic entry.
      qc.setQueryData<ChatHistoryResponse>(
        chatKeys.history(sessionId),
        (prev) => {
          if (!prev) return prev;
          return {
            ...prev,
            messages: prev.messages.filter(
              (m) => m._client_id !== failed.id
            ),
          };
        }
      );
      sendMessage.mutate({ sessionId, message: failed.content });
    },
    [qc, sendMessage, sessionId]
  );

  const handleEditMessage = useCallback((content: string) => {
    composerRef.current?.setValue(content);
    composerRef.current?.focus();
  }, []);

  const handleCancel = useCallback(() => {
    cancelWsStream(sessionId);
  }, [sessionId]);

  const handleResume = useCallback(
    (response: string) => {
      if (!sessionId) return;
      resumeMessage.mutate({ sessionId, userResponse: response });
    },
    [resumeMessage, sessionId]
  );

  const handleDismissInterrupt = useCallback(() => {
    if (!sessionId) return;
    // Optimistic clear: streamPhase AND pending_interrupt in the cached
    // history. The latter is critical — otherwise the hydration effect
    // resurrects the bubble from the stale cache on the very next render.
    qc.setQueryData<ChatStreamPhase>(chatKeys.streamPhase(sessionId), {
      status: "idle",
    });
    qc.setQueryData<ChatHistoryResponse>(chatKeys.history(sessionId), (prev) =>
      prev ? { ...prev, pending_interrupt: null } : prev,
    );
    // Fire-and-await the backend dismiss; once it returns, invalidate
    // history so the cache is reconciled with the real (cleared) state.
    void sendDismiss(sessionId).finally(() => {
      qc.invalidateQueries({ queryKey: chatKeys.history(sessionId) });
    });
  }, [qc, sessionId]);

  const showEmpty = !sessionId || viewMessages.length === 0;
  const isSending =
    sendMessage.isPending || createSession.isPending || resumeMessage.isPending;
  const isInterrupted = streamPhase.status === "interrupted";

  return (
    <div className="flex h-full flex-col">
      <ScrollArea className="min-h-0 flex-1">
        <AnimatePresence mode="wait" initial={true}>
          {showEmpty ? (
            <motion.div
              key="empty"
              initial={{ opacity: 0, y: 0 }}
              animate={{ opacity: 1, y: 0, transition: { duration: 0.2 } }}
              exit={{ opacity: 0, y: -40, transition: { duration: 0.25, ease: "easeIn" } }}
              className="flex min-h-full items-center justify-center px-4 md:px-6"
            >
              <EmptyState onSelectPrompt={handleSuggestion} />
            </motion.div>
          ) : (
            <motion.div
              key="list"
              initial={{ opacity: 0, y: 32 }}
              animate={{ opacity: 1, y: 0, transition: { duration: 0.35, ease: [0.22, 1, 0.36, 1] } }}
              exit={{ opacity: 0, transition: { duration: 0.1 } }}
              className="mx-auto w-full max-w-3xl px-4 md:px-6"
            >
              <MessageList
                messages={viewMessages}
                isAgentTyping={isSending}
                typingAgent={currentAgent}
                onRetryMessage={handleRetryMessage}
                onEditMessage={handleEditMessage}
              />
            </motion.div>
          )}
        </AnimatePresence>
      </ScrollArea>

      <div className="border-t border-border bg-background/80 backdrop-blur-sm">
        <div className="mx-auto w-full max-w-3xl px-4 py-3 md:px-6 md:py-4">
          <ThinkingStrip phase={streamPhase} className="mb-2" onCancel={handleCancel} />
          {isInterrupted ? (
            <HitlPromptBubble
              question={streamPhase.question}
              onSubmit={handleResume}
              onDismiss={handleDismissInterrupt}
              disabled={resumeMessage.isPending}
            />
          ) : (
            <MessageComposer
              ref={composerRef}
              isSending={isSending}
              onSubmit={handleSubmit}
              skills={skills}
            />
          )}
        </div>
      </div>
    </div>
  );
}
