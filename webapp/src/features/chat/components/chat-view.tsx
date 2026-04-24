"use client";

import { useMemo, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import { ScrollArea } from "@/components/ui/scroll-area";
import { AgentContextBar } from "@/features/chat/components/agent-context-bar";
import { EmptyState } from "@/features/chat/components/empty-state";
import { MessageComposer } from "@/features/chat/components/message-composer";
import type { MessageComposerHandle } from "@/features/chat/components/message-composer";
import { MessageList } from "@/features/chat/components/message-list";
import { normalizeAgentName } from "@/features/chat/lib/message-utils";
import {
  historyToViewMessages,
  useCreateSessionMutation,
  useHistoryQuery,
  useSendMessageMutation,
} from "@/features/chat/queries";
import type { AgentName } from "@/types";

interface ChatViewProps {
  sessionId: string | null;
}

export function ChatView({ sessionId }: ChatViewProps) {
  const router = useRouter();
  const historyQuery = useHistoryQuery(sessionId);
  const createSession = useCreateSessionMutation();
  const sendMessage = useSendMessageMutation();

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

  const showEmpty = !sessionId || viewMessages.length === 0;
  const isSending = sendMessage.isPending || createSession.isPending;

  return (
    <div className="flex h-full flex-col">
      {sessionId && viewMessages.length > 0 ? (
        <AgentContextBar agent={currentAgent} />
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
            />
          </div>
        )}
      </ScrollArea>

      <div className="border-t border-border bg-background/80 backdrop-blur-sm">
        <div className="mx-auto w-full max-w-3xl px-4 py-3 md:px-6 md:py-4">
          <MessageComposer
            ref={composerRef}
            isSending={isSending}
            onSubmit={handleSubmit}
          />
          <p className="mt-2 text-center text-xs text-muted-foreground">
            Press <kbd className="rounded border border-border px-1 font-mono">Enter</kbd>{" "}
            to send &middot;{" "}
            <kbd className="rounded border border-border px-1 font-mono">
              Shift + Enter
            </kbd>{" "}
            for newline
          </p>
        </div>
      </div>
    </div>
  );
}
