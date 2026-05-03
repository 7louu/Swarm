"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import type {
  AgentName,
  ChatHistoryResponse,
  ChatMessageResponse,
  ChatSession,
  ChatSessionListResponse,
  TrailEntry,
} from "@/types";
import { ApiResponseError, apiUrl } from "@/lib/api";
import { chatApi } from "./api";
import { openSseStream } from "./lib/sse";
import type { ChatViewMessage } from "./types";
import { toViewMessage } from "./types";

export const chatKeys = {
  all: ["chat"] as const,
  sessions: () => [...chatKeys.all, "sessions"] as const,
  history: (sessionId: string) =>
    [...chatKeys.all, "history", sessionId] as const,
  streamPhase: (sessionId: string) =>
    [...chatKeys.all, "stream-phase", sessionId] as const,
  saved: (sessionId: string) =>
    [...chatKeys.all, "saved", sessionId] as const,
};

export type ChatStreamPhase =
  | { status: "idle" }
  | { status: "sending" }
  | { status: "thinking" }
  | { status: "agent_active"; agent: AgentName | null }
  | { status: "interrupted"; question: string; hop: number | null }
  | { status: "done" }
  | { status: "error"; code: string; message: string };

export function useStreamPhase(sessionId: string | null) {
  return useQuery<ChatStreamPhase>({
    queryKey: sessionId
      ? chatKeys.streamPhase(sessionId)
      : [...chatKeys.all, "stream-phase", "none"],
    queryFn: () => ({ status: "idle" }),
    enabled: Boolean(sessionId),
    staleTime: Infinity,
    initialData: { status: "idle" },
  });
}

/**
 * Read-only "saved" flash flag for a session. Briefly true (~2s) after a
 * `done` SSE event so the UI can surface a checkpoint indicator. Lives in
 * the React Query cache rather than component state so multiple consumers
 * can subscribe and it survives sidebar/route re-renders.
 */
export function useSavedFlash(sessionId: string | null) {
  return useQuery<boolean>({
    queryKey: sessionId
      ? chatKeys.saved(sessionId)
      : [...chatKeys.all, "saved", "none"],
    queryFn: () => false,
    enabled: Boolean(sessionId),
    staleTime: Infinity,
    initialData: false,
  });
}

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
}

// Hard ceiling on agent processing. Matches backend expectations and prevents
// indefinite "sending" spinners when something upstream is wedged.
const SEND_TIMEOUT_MS = 90_000;

// Per-session AbortController registry. Allows external cancel ("Stop"
// button) to abort the in-flight SSE stream for a given conversation. A
// session can only have one active turn at a time; registering a new
// controller while one is active aborts the previous stream.
const activeSseControllers = new Map<string, AbortController>();

// Tracks sessions whose in-flight stream was aborted by the user (vs by the
// 90s safety timeout). The mutation's `onError` consumer reads this once and
// removes the entry.
const userCancelledSessions = new Set<string>();

/**
 * Abort the in-flight SSE stream for a session, if any.
 * Triggered by the "Stop" button. The mutation's onError handler then flips
 * the optimistic user bubble to status "cancelled".
 */
export function cancelSseStream(sessionId: string | null | undefined): boolean {
  if (!sessionId) return false;
  const controller = activeSseControllers.get(sessionId);
  if (!controller) return false;
  userCancelledSessions.add(sessionId);
  controller.abort();
  return true;
}

/** True if a turn is currently being streamed for this session. */
export function isSseActive(sessionId: string | null | undefined): boolean {
  if (!sessionId) return false;
  const controller = activeSseControllers.get(sessionId);
  return Boolean(controller && !controller.signal.aborted);
}

interface SseStreamError extends Error {
  code: string;
  retriable: boolean;
  status?: number;
}

function isStreamError(err: unknown): err is SseStreamError {
  return err instanceof Error && "code" in err;
}

interface SseTurnResult {
  agent_name: string;
  content: string;
  timestamp: string | null;
  transfer_occurred: boolean;
  disabled_agent: string | null;
}

/**
 * Run an SSE turn (send or resume) and update the React Query cache for
 * each event. Shared by `useSendMessageMutation` and `useResumeMutation`
 * so both flows handle `session_title`, `ack`, `supervisor_decision`,
 * `agent_started`, `agent_message`, `final`, `done`, `interrupt`, and
 * `error` identically.
 *
 * Sets up the per-session AbortController, the 90s safety timeout, and
 * the saved-indicator flash on `done`. Throws `SseStreamError` on
 * server-side `error` events; the AbortController-driven timeout/cancel
 * surfaces as `DOMException("AbortError")` from the fetch reader.
 */
async function runSseTurn(
  qc: ReturnType<typeof useQueryClient>,
  sessionId: string,
  url: string,
  body: Record<string, unknown>,
): Promise<SseTurnResult> {
  // If a previous turn is still streaming for this session (rare; e.g.
  // double-submit before the prior promise resolved), cancel it first.
  activeSseControllers.get(sessionId)?.abort();

  const controller = new AbortController();
  activeSseControllers.set(sessionId, controller);
  const timeoutId = setTimeout(() => controller.abort(), SEND_TIMEOUT_MS);

  let finalAgent = "";
  let finalContent = "";
  let finalDisabledAgent: string | null = null;
  let finalTrail: TrailEntry[] = [];
  let transferOccurred = false;
  let lastTimestamp: string | null = null;

  try {
    const stream = openSseStream({
      url,
      body,
      signal: controller.signal,
    });

    for await (const ev of stream) {
      const data = (ev.data ?? {}) as Record<string, unknown>;
      switch (ev.event) {
        case "session_title": {
          const title = data.title as string | undefined;
          if (title) {
            qc.setQueryData<ChatSessionListResponse>(
              chatKeys.sessions(),
              (prev) =>
                prev
                  ? {
                      sessions: prev.sessions.map((s) =>
                        s.session_id === sessionId ? { ...s, title } : s
                      ),
                    }
                  : prev
            );
          }
          break;
        }
        case "ack": {
          qc.setQueryData<ChatStreamPhase>(
            chatKeys.streamPhase(sessionId),
            { status: "thinking" }
          );
          break;
        }
        case "supervisor_decision": {
          // Accumulate trail entry. Do not surface supervisor terminology
          // in any UI string (UX 3C).
          finalTrail = [
            ...finalTrail,
            {
              hop: (data.hop as number) ?? finalTrail.length + 1,
              from: (data.from_agent as AgentName | null) ?? null,
              to: (data.to_agent as AgentName | "FINISH") ?? "FINISH",
              reason: (data.reason as string) ?? "",
              ts: new Date().toISOString(),
            },
          ];
          break;
        }
        case "agent_started": {
          const agent = (data.agent as AgentName | null) ?? null;
          qc.setQueryData<ChatStreamPhase>(
            chatKeys.streamPhase(sessionId),
            { status: "agent_active", agent }
          );
          break;
        }
        case "agent_message": {
          // Per-hop intermediate messages: ignored for transcript rendering.
          // The canonical assistant bubble is committed on `final`. We only
          // retain the latest agent name for streaming-phase attribution.
          const agent = (data.agent as AgentName | null) ?? null;
          if (agent) {
            qc.setQueryData<ChatStreamPhase>(
              chatKeys.streamPhase(sessionId),
              { status: "agent_active", agent }
            );
          }
          break;
        }
        case "final": {
          finalAgent = (data.agent as string) ?? finalAgent;
          finalContent = (data.content as string) ?? "";
          finalDisabledAgent =
            (data.disabled_agent as string | null) ?? null;
          const trailFromEvent = data.trail as TrailEntry[] | undefined;
          if (Array.isArray(trailFromEvent)) {
            finalTrail = trailFromEvent;
          }
          transferOccurred = finalTrail.length > 1;
          lastTimestamp = new Date().toISOString();
          qc.setQueryData<ChatHistoryResponse>(
            chatKeys.history(sessionId),
            (prev) => ({
              session_id: sessionId,
              current_agent: finalAgent,
              pending_interrupt: null,
              messages: [
                ...(prev?.messages ?? []),
                {
                  type: "assistant",
                  content: finalContent,
                  timestamp: lastTimestamp,
                  agent_name: finalAgent,
                  disabled_agent: finalDisabledAgent,
                  // Stash trail on the history message via _trail private
                  // field so toViewMessage can pick it up. History reload
                  // (server fetch) will not have it (PR-A scope).
                  _trail: finalTrail,
                } as ChatHistoryResponse["messages"][number] & {
                  _trail?: TrailEntry[];
                },
              ],
            })
          );
          break;
        }
        case "interrupt": {
          // HITL: supervisor paused the graph and is asking the user a
          // clarifying question. Surface it through the phase channel; the
          // ChatView reads this and renders the HitlPromptBubble.
          const question = (data.question as string) ?? "";
          const hopRaw = data.hop;
          const hop =
            typeof hopRaw === "number" ? hopRaw : null;
          qc.setQueryData<ChatStreamPhase>(
            chatKeys.streamPhase(sessionId),
            { status: "interrupted", question, hop }
          );
          // Mirror onto history so reload after a hard refresh keeps
          // the prompt visible (the backend also reads pending_interrupt
          // from the checkpoint snapshot).
          qc.setQueryData<ChatHistoryResponse>(
            chatKeys.history(sessionId),
            (prev) =>
              prev
                ? { ...prev, pending_interrupt: { question, hop } }
                : prev
          );
          break;
        }
        case "done": {
          qc.setQueryData<ChatStreamPhase>(
            chatKeys.streamPhase(sessionId),
            { status: "done" }
          );
          // Phase C: brief "saved" flash so the UI can show a checkpoint
          // indicator next to the active session.
          qc.setQueryData<boolean>(chatKeys.saved(sessionId), true);
          setTimeout(() => {
            qc.setQueryData<boolean>(chatKeys.saved(sessionId), false);
          }, 2000);
          break;
        }
        case "error": {
          const err = new Error(
            (data.message as string) ?? "Agent stream failed"
          ) as SseStreamError;
          err.code = (data.code as string) ?? "agent_failed";
          err.retriable = (data.retriable as boolean) ?? true;
          throw err;
        }
        default:
          break;
      }
    }
  } finally {
    clearTimeout(timeoutId);
    // Only delete if this controller is still the active one. A second
    // submit may have replaced it; we don't want to clear someone else's.
    if (activeSseControllers.get(sessionId) === controller) {
      activeSseControllers.delete(sessionId);
    }
  }

  return {
    agent_name: finalAgent,
    content: finalContent,
    timestamp: lastTimestamp,
    transfer_occurred: transferOccurred,
    disabled_agent: finalDisabledAgent,
  };
}

export function useSendMessageMutation() {
  const qc = useQueryClient();
  return useMutation<
    ChatMessageResponse,
    Error,
    { sessionId: string; message: string },
    SendMessageContext
  >({
    mutationFn: async ({ sessionId, message }) => {
      const result = await runSseTurn(qc, sessionId, apiUrl("/api/chat/stream"), {
        session_id: sessionId,
        message,
      });
      return {
        agent_name: result.agent_name,
        content: result.content,
        session_id: sessionId,
        timestamp: result.timestamp ?? new Date().toISOString(),
        transfer_occurred: result.transfer_occurred,
        session_title: null,
        disabled_agent: result.disabled_agent,
      };
    },

    onMutate: async ({ sessionId, message }) => {
      await qc.cancelQueries({ queryKey: chatKeys.history(sessionId) });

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
      qc.setQueryData<ChatStreamPhase>(chatKeys.streamPhase(sessionId), {
        status: "sending",
      });

      return { optimisticId, sessionId };
    },

    onError: (err, { sessionId }, context) => {
      // Keep the optimistic message in place but flip it to "failed" or
      // "cancelled" so the user can see what they typed, retry it, or copy
      // it out.
      let code = "unknown";
      let detail = err?.message ?? "Unable to send message";
      let bubbleStatus: "failed" | "cancelled" = "failed";

      const wasUserCancelled = userCancelledSessions.delete(sessionId);

      if (err instanceof DOMException && err.name === "AbortError") {
        if (wasUserCancelled) {
          code = "cancelled";
          detail = "Stopped";
          bubbleStatus = "cancelled";
        } else {
          code = "timeout";
          detail = "The agent took too long to respond. Try again.";
        }
      } else if (isStreamError(err)) {
        code = err.code;
        detail = err.message;
      } else if (err instanceof ApiResponseError) {
        const data = err.data as unknown as
          | { error?: { code?: string; message?: string; retriable?: boolean } }
          | undefined;
        if (data?.error) {
          code = data.error.code ?? code;
          detail = data.error.message ?? detail;
        } else {
          code = `http_${err.status}`;
          detail = err.message;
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
                    _status: bubbleStatus,
                    _error_code: code,
                    _error_message: detail,
                  }
                : m
            ),
          };
        }
      );
      qc.setQueryData<ChatStreamPhase>(chatKeys.streamPhase(sessionId), {
        status: "error",
        code,
        message: detail,
      });
    },

    onSuccess: (_response, { sessionId }, context) => {
      // Mark the optimistic user bubble as sent. Assistant message and
      // session title were already written by the SSE event handlers.
      qc.setQueryData<ChatHistoryResponse>(
        chatKeys.history(sessionId),
        (prev) => {
          if (!prev) return prev;
          return {
            ...prev,
            messages: prev.messages.map((m) =>
              m._client_id === context?.optimisticId
                ? { ...m, _status: "sent" as const }
                : m
            ),
          };
        }
      );
    },
  });
}

interface ResumeContext {
  optimisticId: string;
  sessionId: string;
}

/**
 * Resume a paused HITL conversation. The user provided a clarification in
 * response to the supervisor's interrupt question; this mutation appends
 * the response as an optimistic user bubble, calls `/api/chat/resume`,
 * and reuses the same SSE event loop as the send mutation. On success the
 * optimistic bubble is marked sent; on error it is marked failed/cancelled.
 */
export function useResumeMutation() {
  const qc = useQueryClient();
  return useMutation<
    SseTurnResult,
    Error,
    { sessionId: string; userResponse: string },
    ResumeContext
  >({
    mutationFn: async ({ sessionId, userResponse }) => {
      return runSseTurn(qc, sessionId, apiUrl("/api/chat/resume"), {
        session_id: sessionId,
        user_response: userResponse,
      });
    },

    onMutate: async ({ sessionId, userResponse }) => {
      await qc.cancelQueries({ queryKey: chatKeys.history(sessionId) });

      const optimisticId = `opt-${crypto.randomUUID()}`;

      // Optimistically append the user's clarification as a user bubble
      // and clear pending_interrupt so the HITL prompt hides immediately.
      qc.setQueryData<ChatHistoryResponse>(
        chatKeys.history(sessionId),
        (prev) => ({
          session_id: sessionId,
          current_agent: prev?.current_agent ?? null,
          pending_interrupt: null,
          messages: [
            ...(prev?.messages ?? []),
            {
              type: "user",
              content: userResponse,
              timestamp: new Date().toISOString(),
              agent_name: null,
              _client_id: optimisticId,
              _status: "sending",
            },
          ],
        })
      );
      qc.setQueryData<ChatStreamPhase>(chatKeys.streamPhase(sessionId), {
        status: "sending",
      });

      return { optimisticId, sessionId };
    },

    onError: (err, { sessionId }, context) => {
      let code = "unknown";
      let detail = err?.message ?? "Unable to resume";
      let bubbleStatus: "failed" | "cancelled" = "failed";

      const wasUserCancelled = userCancelledSessions.delete(sessionId);

      if (err instanceof DOMException && err.name === "AbortError") {
        if (wasUserCancelled) {
          code = "cancelled";
          detail = "Stopped";
          bubbleStatus = "cancelled";
        } else {
          code = "timeout";
          detail = "The agent took too long to respond. Try again.";
        }
      } else if (isStreamError(err)) {
        code = err.code;
        detail = err.message;
      } else if (err instanceof ApiResponseError) {
        const data = err.data as unknown as
          | { error?: { code?: string; message?: string; retriable?: boolean } }
          | undefined;
        if (data?.error) {
          code = data.error.code ?? code;
          detail = data.error.message ?? detail;
        } else {
          code = `http_${err.status}`;
          detail = err.message;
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
                    _status: bubbleStatus,
                    _error_code: code,
                    _error_message: detail,
                  }
                : m
            ),
          };
        }
      );
      qc.setQueryData<ChatStreamPhase>(chatKeys.streamPhase(sessionId), {
        status: "error",
        code,
        message: detail,
      });
    },

    onSuccess: (_result, { sessionId }, context) => {
      qc.setQueryData<ChatHistoryResponse>(
        chatKeys.history(sessionId),
        (prev) => {
          if (!prev) return prev;
          return {
            ...prev,
            messages: prev.messages.map((m) =>
              m._client_id === context?.optimisticId
                ? { ...m, _status: "sent" as const }
                : m
            ),
          };
        }
      );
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
