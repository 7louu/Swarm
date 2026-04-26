import { api } from "@/lib/api";
import type {
  ChatHistoryResponse,
  ChatMessageRequest,
  ChatMessageResponse,
  ChatSession,
  ChatSessionListResponse,
} from "@/types";

export const chatApi = {
  createSession: (title?: string) =>
    api.post<ChatSession>("/api/chat/session", title ? { title } : undefined),

  listSessions: () => api.get<ChatSessionListResponse>("/api/chat/sessions"),

  getHistory: (sessionId: string) =>
    api.get<ChatHistoryResponse>(
      `/api/chat/history/${encodeURIComponent(sessionId)}`
    ),

  sendMessage: (body: ChatMessageRequest, init?: { signal?: AbortSignal }) =>
    api.post<ChatMessageResponse>("/api/chat/message", body, init),

  deleteSession: (sessionId: string) =>
    api.delete<void>(`/api/chat/session/${encodeURIComponent(sessionId)}`),

  renameSession: (sessionId: string, title: string) =>
    api.patch<ChatSession>(
      `/api/chat/session/${encodeURIComponent(sessionId)}/title`,
      { title }
    ),
};
