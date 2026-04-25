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

export function useSendMessageMutation() {
  const qc = useQueryClient();
  return useMutation<
    ChatMessageResponse,
    Error,
    { sessionId: string; message: string },
    SendMessageContext
  >({
    mutationFn: ({ sessionId, message }) =>
      chatApi.sendMessage({ session_id: sessionId, message }),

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
            },
          ],
        })
      );

      return { optimisticId, sessionId, previousHistory };
    },

    onError: (_err, { sessionId }, context) => {
      if (context?.previousHistory) {
        qc.setQueryData(
          chatKeys.history(sessionId),
          context.previousHistory
        );
      }
    },

    onSuccess: (response, { sessionId }) => {
      qc.setQueryData<ChatHistoryResponse>(
        chatKeys.history(sessionId),
        (prev) => ({
          session_id: sessionId,
          current_agent: response.agent_name,
          messages: [
            ...(prev?.messages ?? []),
            {
              type: "assistant",
              content: response.content,
              timestamp: response.timestamp,
              agent_name: response.agent_name,
              disabled_agent: response.disabled_agent ?? null,
            },
          ],
        })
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
