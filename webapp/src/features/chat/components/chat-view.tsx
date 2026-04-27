"use client";

import { useMemo, useRef, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { ScrollArea } from "@/components/ui/scroll-area";
import { AgentContextBar } from "@/features/chat/components/agent-context-bar";
import { EmptyState } from "@/features/chat/components/empty-state";
import { MessageComposer } from "@/features/chat/components/message-composer";
import type { MessageComposerHandle } from "@/features/chat/components/message-composer";
import { MessageList } from "@/features/chat/components/message-list";
import { ThinkingStrip } from "@/features/chat/components/thinking-strip";
import { normalizeAgentName } from "@/features/chat/lib/message-utils";
import {
  chatKeys,
  historyToViewMessages,
  useCreateSessionMutation,
  useHistoryQuery,
  useSendMessageMutation,
  useSessionsQuery,
  useStreamPhase,
} from "@/features/chat/queries";
import type { AgentName, ChatHistoryResponse } from "@/types";
import type { ChatViewMessage } from "@/features/chat/types";
import { useSkillsQuery } from "@/features/studio/queries";

interface ChatViewProps {
  sessionId: string | null;
}

export function ChatView({ sessionId }: ChatViewProps) {
  const router = useRouter();
  const qc = useQueryClient();
  const historyQuery = useHistoryQuery(sessionId);
  const createSession = useCreateSessionMutation();
  const sendMessage = useSendMessageMutation();
  const streamPhaseQuery = useStreamPhase(sessionId);
  const streamPhase = streamPhaseQuery.data ?? { status: "idle" as const };
  const sessionsQuery = useSessionsQuery();
  const skillsQuery = useSkillsQuery();
  const skills = skillsQuery.data?.skills ?? [];
  const sessionTitle = useMemo(() => {
    if (!sessionId) return null;
    const match = sessionsQuery.data?.find(
      (s) => s.session_id === sessionId,
    );
    return match?.title ?? null;
  }, [sessionId, sessionsQuery.data]);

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
      if (!sessionId || failed.status !== "failed") return;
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

  const showEmpty = !sessionId || viewMessages.length === 0;
  const isSending = sendMessage.isPending || createSession.isPending;

  return (
    <div className="flex h-full flex-col">
      {sessionId && viewMessages.length > 0 ? (
        <AgentContextBar
          agent={currentAgent}
          title={sessionTitle}
          phase={streamPhase}
        />
      ) : null}

      <ScrollArea className="min-h-0 flex-1">
        {showEmpty ? (
          <div className="flex min-h-full items-center justify-center px-4 md:px-6">
            <EmptyState onSelectPrompt={handleSuggestion} />
          </div>
        ) : (
          <div className="mx-auto w-full max-w-3xl px-4 md:px-6">
            <MessageList
              messages={viewMessages}
              isAgentTyping={isSending}
              typingAgent={currentAgent}
              onRetryMessage={handleRetryMessage}
            />
          </div>
        )}
      </ScrollArea>

      <div className="border-t border-border bg-background/80 backdrop-blur-sm">
        <div className="mx-auto w-full max-w-3xl px-4 py-3 md:px-6 md:py-4">
          <ThinkingStrip phase={streamPhase} className="mb-2" />
          <MessageComposer
            ref={composerRef}
            isSending={isSending}
            onSubmit={handleSubmit}
            skills={skills}
          />
        </div>
      </div>
    </div>
  );
}
