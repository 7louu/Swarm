"use client";

import { useMemo, useRef, useEffect } from "react";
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
import { useChatUIStore } from "@/features/chat/stores/chat-ui-store";
import type { AgentName } from "@/types";

export default function ChatPage() {
  const activeSessionId = useChatUIStore((s) => s.activeSessionId);
  const setActiveSessionId = useChatUIStore((s) => s.setActiveSessionId);

  const historyQuery = useHistoryQuery(activeSessionId);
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
    if (activeSessionId) {
      composerRef.current?.focus();
    }
  }, [activeSessionId]);

  const handleSubmit = async (message: string) => {
    let sessionId = activeSessionId;
    if (!sessionId) {
      const session = await createSession.mutateAsync();
      sessionId = session.session_id;
      setActiveSessionId(sessionId);
    }
    sendMessage.mutate({ sessionId, message });
  };

  const handleSuggestion = (prompt: string) => {
    composerRef.current?.setValue(prompt);
    composerRef.current?.focus();
  };

  const showEmpty = !activeSessionId || viewMessages.length === 0;
  const isSending = sendMessage.isPending || createSession.isPending;

  return (
    <div className="flex h-full flex-col">
      {activeSessionId && viewMessages.length > 0 ? (
        <AgentContextBar agent={currentAgent} />
      ) : null}

      <ScrollArea className="min-h-0 flex-1">
        {showEmpty ? (
          <div className="flex min-h-full items-center justify-center">
            <EmptyState onSelectPrompt={handleSuggestion} />
          </div>
        ) : (
          <MessageList
            messages={viewMessages}
            isAgentTyping={isSending}
            typingAgent={currentAgent}
          />
        )}
      </ScrollArea>

      <div className="border-t border-border bg-background/80 px-3 py-3 backdrop-blur md:px-6 md:py-4">
        <div className="mx-auto w-full max-w-3xl">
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
