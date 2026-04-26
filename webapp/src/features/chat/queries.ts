"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import type {
  ChatHistoryResponse,
  ChatMessageResponse,
  ChatSession,
  ChatSessionListResponse,
} from "@/types";
import { ApiResponseError } from "@/lib/api";
import { chatApi } from "./api";
import type { ChatViewMessage } from "./types";
import { toViewMessage } from "./types";

export const chatKeys = {
  all: ["chat"] as const,
  sessions: () => [...chatKeys.all, "sessions"] as const,
  history: (sessionId: string) =>
    [...chatKeys.all, "history", sessionId] as const,
};

export function useSessionsQuery() {
  return useQuery({
    queryKey: chatKeys.sessions(),
    queryFn: chatApi.listSessions,
    select: (data: ChatSessionListResponse) => data.sessions,
  });
}

export function useHistoryQuery(sessionId: string | null) {
  return useQuery({
    queryKey: sessionId ? chatKeys.history(sessionId) : chatKeys.all,
    queryFn: () => chatApi.getHistory(sessionId as string),
    enabled: Boolean(sessionId),
  });
}

export function useCreateSessionMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (title?: string) => chatApi.createSession(title),
    onSuccess: (session: ChatSession) => {
      qc.setQueryData<ChatSessionListResponse>(
        chatKeys.sessions(),
        (prev) => ({
          sessions: [session, ...(prev?.sessions ?? [])],
        })
      );
      qc.setQueryData<ChatHistoryResponse>(
        chatKeys.history(session.session_id),
        {
          session_id: session.session_id,
          messages: [],
          current_agent: null,
        }
      );
    },
  });
}

export function useDeleteSessionMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (sessionId: string) => chatApi.deleteSession(sessionId),
    onSuccess: (_void, sessionId) => {
      qc.setQueryData<ChatSessionListResponse>(
        chatKeys.sessions(),
        (prev) => ({
          sessions: (prev?.sessions ?? []).filter(
            (s) => s.session_id !== sessionId
          ),
        })
      );
      qc.removeQueries({ queryKey: chatKeys.history(sessionId) });
    },
  });
}

interface SendMessageContext {
  optimisticId: string;
  sessionId: string;
  previousHistory?: ChatHistoryResponse;
}

// Hard ceiling on agent processing. Matches backend expectations and prevents
// indefinite "sending" spinners when something upstream is wedged.
const SEND_TIMEOUT_MS = 90_000;

export function useSendMessageMutation() {
  const qc = useQueryClient();
  return useMutation<
    ChatMessageResponse,
    Error,
    { sessionId: string; message: string },
    SendMessageContext
  >({
    mutationFn: ({ sessionId, message }) => {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), SEND_TIMEOUT_MS);
      return chatApi
        .sendMessage(
          { session_id: sessionId, message },
          { signal: controller.signal }
        )
        .finally(() => clearTimeout(timeoutId));
    },

    onMutate: async ({ sessionId, message }) => {
      await qc.cancelQueries({ queryKey: chatKeys.history(sessionId) });

      const previousHistory = qc.getQueryData<ChatHistoryResponse>(
        chatKeys.history(sessionId)
      );

      const optimisticId = `opt-${crypto.randomUUID()}`;
      const optimisticMsg: ChatViewMessage = {
        id: optimisticId,
        type: "user",
        content: message,
        timestamp: new Date().toISOString(),
        agent_name: null,
        status: "sending",
      };

      qc.setQueryData<ChatHistoryResponse>(
        chatKeys.history(sessionId),
        (prev) => ({
          session_id: sessionId,
          current_agent: prev?.current_agent ?? null,
          messages: [
            ...(prev?.messages ?? []),
            {
              type: "user",
              content: message,
              timestamp: optimisticMsg.timestamp,
              agent_name: null,
              _client_id: optimisticId,
              _status: "sending",
            },
          ],
        })
      );

      return { optimisticId, sessionId, previousHistory };
    },

    onError: (err, { sessionId }, context) => {
      // Keep the optimistic message in place but flip it to "failed" so the
      // user can see what they typed, retry it, or copy it out. Reverting on
      // error (the previous behavior) caused silent data loss whenever the
      // agent took too long or the LLM was unavailable.
      let code = "unknown";
      let detail = err?.message ?? "Unable to send message";
      let retriable = true;

      if (err instanceof DOMException && err.name === "AbortError") {
        code = "timeout";
        detail = "The agent took too long to respond. Try again.";
      } else if (err instanceof ApiResponseError) {
        const data = err.data as unknown as
          | { error?: { code?: string; message?: string; retriable?: boolean } }
          | undefined;
        if (data?.error) {
          code = data.error.code ?? code;
          detail = data.error.message ?? detail;
          retriable = data.error.retriable ?? true;
        } else {
          code = `http_${err.status}`;
          detail = err.message;
          retriable = err.status >= 500;
        }
      }

      qc.setQueryData<ChatHistoryResponse>(
        chatKeys.history(sessionId),
        (prev) => {
          if (!prev) return prev;
          return {
            ...prev,
            messages: prev.messages.map((m) =>
              m._client_id === context?.optimisticId
                ? {
                    ...m,
                    _status: "failed",
                    _error_code: code,
                    _error_message: detail,
                  }
                : m
            ),
          };
        }
      );

      // Surface retriability to the dev console for now; UI affordance comes
      // from the message bubble.
      void retriable;
    },

    onSuccess: (response, { sessionId }, context) => {
      qc.setQueryData<ChatHistoryResponse>(
        chatKeys.history(sessionId),
        (prev) => {
          const cleaned = (prev?.messages ?? []).map((m) =>
            m._client_id === context?.optimisticId
              ? { ...m, _status: "sent" as const }
              : m
          );
          return {
            session_id: sessionId,
            current_agent: response.agent_name,
            messages: [
              ...cleaned,
              {
                type: "assistant",
                content: response.content,
                timestamp: response.timestamp,
                agent_name: response.agent_name,
                disabled_agent: response.disabled_agent ?? null,
              },
            ],
          };
        }
      );

      if (response.session_title != null) {
        qc.setQueryData<ChatSessionListResponse>(
          chatKeys.sessions(),
          (prev) =>
            prev
              ? {
                  sessions: prev.sessions.map((s) =>
                    s.session_id === sessionId
                      ? { ...s, title: response.session_title! }
                      : s
                  ),
                }
              : prev
        );
      }
    },
  });
}

export function useRenameSessionMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ sessionId, title }: { sessionId: string; title: string }) =>
      chatApi.renameSession(sessionId, title),
    onSuccess: (updatedSession: ChatSession) => {
      qc.setQueryData<ChatSessionListResponse>(
        chatKeys.sessions(),
        (prev) =>
          prev
            ? {
                sessions: prev.sessions.map((s) =>
                  s.session_id === updatedSession.session_id
                    ? { ...s, title: updatedSession.title }
                    : s
                ),
              }
            : prev
      );
    },
  });
}

export function historyToViewMessages(
  history: ChatHistoryResponse | undefined
): ChatViewMessage[] {
  if (!history) return [];
  return history.messages.map((m, i) => toViewMessage(m, i));
}
