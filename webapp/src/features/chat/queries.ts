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
  ToolCallEntry,
  TrailEntry,
} from "@/types";
import { ApiResponseError } from "@/lib/api";
import { chatApi } from "./api";
import { openWsStream, sendStop, closeSessionWs } from "./lib/ws";
import type { ChatViewMessage } from "./types";
import { toViewMessage } from "./types";

export const chatKeys = {
  all: ["chat"] as const,
  sessions: () => [...chatKeys.all, "sessions"] as const,
  history: (sessionId: string) =>
    [...chatKeys.all, "history", sessionId] as const,
  streamPhase: (sessionId: string) =>
    [...chatKeys.all, "stream-phase", sessionId] as const,
  liveTrail: (sessionId: string) =>
    [...chatKeys.all, "live-trail", sessionId] as const,
  liveToolCalls: (sessionId: string) =>
    [...chatKeys.all, "live-tool-calls", sessionId] as const,
  saved: (sessionId: string) =>
    [...chatKeys.all, "saved", sessionId] as const,
};

export type ChatStreamPhase =
  | { status: "idle" }
  | { status: "sending" }
  | { status: "thinking" }
  | { status: "agent_active"; agent: AgentName | null }
  | { status: "slow" }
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

export function useLiveTrail(sessionId: string | null) {
  return useQuery<TrailEntry[]>({
    queryKey: sessionId
      ? chatKeys.liveTrail(sessionId)
      : [...chatKeys.all, "live-trail", "none"],
    queryFn: () => [],
    enabled: Boolean(sessionId),
    staleTime: Infinity,
    initialData: [],
  });
}

export function useLiveToolCalls(sessionId: string | null) {
  return useQuery<ToolCallEntry[]>({
    queryKey: sessionId
      ? chatKeys.liveToolCalls(sessionId)
      : [...chatKeys.all, "live-tool-calls", "none"],
    queryFn: () => [],
    enabled: Boolean(sessionId),
    staleTime: Infinity,
    initialData: [],
  });
}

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
      closeSessionWs(sessionId);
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
  provisionalId: string;
  sessionId: string;
}

const SEND_WARN_MS = 60_000;
const SEND_TIMEOUT_MS = 180_000;
const activeTurnControllers = new Map<string, AbortController>();
const userCancelledSessions = new Set<string>();

export function cancelWsStream(sessionId: string | null | undefined): boolean {
  if (!sessionId) return false;
  const controller = activeTurnControllers.get(sessionId);
  if (!controller) return false;
  userCancelledSessions.add(sessionId);
  sendStop(sessionId);
  controller.abort();
  return true;
}

export function isWsActive(sessionId: string | null | undefined): boolean {
  if (!sessionId) return false;
  const controller = activeTurnControllers.get(sessionId);
  return Boolean(controller && !controller.signal.aborted);
}

interface WsStreamError extends Error {
  code: string;
  retriable: boolean;
  status?: number;
}

function isStreamError(err: unknown): err is WsStreamError {
  return err instanceof Error && "code" in err;
}

interface WsTurnResult {
  agent_name: string;
  content: string;
  timestamp: string | null;
  transfer_occurred: boolean;
  disabled_agent: string | null;
}

function stripToolCallJson(raw: string): string {
  return raw
    .replace(
      /\s*\{\s*"(?:tool|summary|success|arguments|data|name|signal)"\s*:[\s\S]*$/,
      "",
    )
    .trim();
}

async function runWsTurn(
  qc: ReturnType<typeof useQueryClient>,
  sessionId: string,
  payload: Record<string, unknown>,
  provisionalId: string,
): Promise<WsTurnResult> {
  activeTurnControllers.get(sessionId)?.abort();

  const controller = new AbortController();
  activeTurnControllers.set(sessionId, controller);
  const warnId = setTimeout(() => {
    if (!controller.signal.aborted) {
      qc.setQueryData<ChatStreamPhase>(
        chatKeys.streamPhase(sessionId),
        { status: "slow" },
      );
    }
  }, SEND_WARN_MS);
  const timeoutId = setTimeout(() => controller.abort(), SEND_TIMEOUT_MS);
  const onAbort = () => {
    sendStop(sessionId);
  };
  controller.signal.addEventListener("abort", onAbort, { once: true });

  let finalAgent = "";
  let finalContent = "";
  let finalDisabledAgent: string | null = null;
  let finalTrail: TrailEntry[] = [];
  let transferOccurred = false;
  let lastTimestamp: string | null = null;
  let streamingContent = "";
  let provisionalAgent: AgentName | null = null;
  let sawTerminal = false;

  const upsertProvisionalBubble = (agent: AgentName | null) => {
    qc.setQueryData<ChatHistoryResponse>(
      chatKeys.history(sessionId),
      (prev) => {
        if (!prev) return prev;
        const exists = prev.messages.some(
          (m) => m._client_id === provisionalId
        );
        if (exists) {
          return {
            ...prev,
            messages: prev.messages.map((m) =>
              m._client_id === provisionalId
                ? {
                    ...m,
                    agent_name: agent,
                    _streaming_content: streamingContent,
                  }
                : m
            ),
          };
        }
        return {
          ...prev,
          messages: [
            ...prev.messages,
            {
              type: "assistant",
              content: "",
              timestamp: null,
              agent_name: agent,
              _client_id: provisionalId,
              _provisional: true,
              _streaming_content: streamingContent,
            },
          ],
        };
      }
    );
  };

  const removeProvisionalBubble = () => {
    qc.setQueryData<ChatHistoryResponse>(
      chatKeys.history(sessionId),
      (prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          messages: prev.messages.filter(
            (m) => m._client_id !== provisionalId
          ),
        };
      }
    );
  };

  try {
    const stream = openWsStream({
      sessionId,
      payload,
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
          qc.setQueryData<TrailEntry[]>(
            chatKeys.liveTrail(sessionId),
            finalTrail
          );
          break;
        }
        case "agent_started": {
          const agent = (data.agent as AgentName | null) ?? null;
          provisionalAgent = agent;
          qc.setQueryData<ChatStreamPhase>(
            chatKeys.streamPhase(sessionId),
            { status: "agent_active", agent }
          );
          break;
        }
        case "tool_start": {
          const callId = data.call_id as string;
          qc.setQueryData<ToolCallEntry[]>(
            chatKeys.liveToolCalls(sessionId),
            (prev) => {
              const existing = prev ?? [];
              if (existing.some((e) => e.call_id === callId)) return existing;
              return [
                ...existing,
                {
                  call_id: callId,
                  tool_name: data.tool_name as string,
                  display_label: data.display_label as string,
                  agent: data.agent as string,
                  status: "pending",
                },
              ];
            }
          );
          break;
        }
        case "tool_end": {
          const callId = data.call_id as string;
          const success = data.success as boolean;
          qc.setQueryData<ToolCallEntry[]>(
            chatKeys.liveToolCalls(sessionId),
            (prev) => {
              if (!prev) return prev;
              return prev.map((e) =>
                e.call_id === callId
                  ? { ...e, status: success ? "done" : "failed" }
                  : e
              );
            }
          );
          break;
        }
        case "token": {
          const chunk = (data.chunk as string) ?? "";
          if (!chunk) break;
          const evAgent: AgentName | null =
            (data.agent as AgentName | null) ?? provisionalAgent;
          provisionalAgent = evAgent;
          streamingContent += chunk;
          upsertProvisionalBubble(evAgent);
          break;
        }
        case "agent_message": {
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
          sawTerminal = true;
          finalAgent = (data.agent as string) ?? finalAgent;
          finalContent = stripToolCallJson((data.content as string) ?? "");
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
            (prev) => {
              const base = prev ?? {
                session_id: sessionId,
                current_agent: null,
                messages: [],
              };
              const withoutProvisional = base.messages.filter(
                (m) => m._client_id !== provisionalId
              );
              return {
                ...base,
                session_id: sessionId,
                current_agent: finalAgent,
                pending_interrupt: null,
                messages: [
                  ...withoutProvisional,
                  {
                    type: "assistant",
                    content: finalContent,
                    timestamp: lastTimestamp,
                    agent_name: finalAgent,
                    disabled_agent: finalDisabledAgent,
                    _trail: finalTrail,
                    tool_calls: (data.tool_calls as ToolCallEntry[]) ?? [],
                  } as ChatHistoryResponse["messages"][number] & {
                    _trail?: TrailEntry[];
                  },
                ],
              };
            }
          );
          break;
        }
        case "interrupt": {
          sawTerminal = true;
          const question = (data.question as string) ?? "";
          const hopRaw = data.hop;
          const hop =
            typeof hopRaw === "number" ? hopRaw : null;
          qc.setQueryData<ChatStreamPhase>(
            chatKeys.streamPhase(sessionId),
            { status: "interrupted", question, hop }
          );
          removeProvisionalBubble();
          qc.setQueryData<ChatHistoryResponse>(
            chatKeys.history(sessionId),
            (prev) =>
              prev
                ? { ...prev, pending_interrupt: { question, hop } }
                : prev
          );
          qc.setQueryData<ToolCallEntry[]>(chatKeys.liveToolCalls(sessionId), []);
          break;
        }
        case "done": {
          sawTerminal = true;
          qc.setQueryData<ChatStreamPhase>(
            chatKeys.streamPhase(sessionId),
            { status: "done" }
          );
          qc.setQueryData<ToolCallEntry[]>(chatKeys.liveToolCalls(sessionId), []);
          qc.setQueryData<boolean>(chatKeys.saved(sessionId), true);
          setTimeout(() => {
            qc.setQueryData<boolean>(chatKeys.saved(sessionId), false);
          }, 2000);
          break;
        }
        case "error": {
          sawTerminal = true;
          removeProvisionalBubble();
          qc.setQueryData<ToolCallEntry[]>(chatKeys.liveToolCalls(sessionId), []);
          const err = new Error(
            (data.message as string) ?? "Agent stream failed"
          ) as WsStreamError;
          err.code = (data.code as string) ?? "agent_failed";
          err.retriable = (data.retriable as boolean) ?? true;
          throw err;
        }
        default:
          break;
      }
    }
    if (!sawTerminal) {
      if (controller.signal.aborted) {
        throw new DOMException("Turn aborted", "AbortError");
      }
      const err = new Error(
        "Connection closed before the agent finished. Please retry."
      ) as WsStreamError;
      err.code = "connection_closed";
      err.retriable = true;
      throw err;
    }
  } catch (err) {
    removeProvisionalBubble();
    throw err;
  } finally {
    clearTimeout(warnId);
    clearTimeout(timeoutId);
    controller.signal.removeEventListener("abort", onAbort);
    if (activeTurnControllers.get(sessionId) === controller) {
      activeTurnControllers.delete(sessionId);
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
    mutationFn: async ({ sessionId, message }, ) => {
      const provisionalId = pendingProvisionalIds.get(sessionId)
        ?? `prov-${crypto.randomUUID()}`;
      pendingProvisionalIds.delete(sessionId);
      const result = await runWsTurn(
        qc,
        sessionId,
        { type: "message", content: message },
        provisionalId,
      );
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
      const provisionalId = `prov-${crypto.randomUUID()}`;
      pendingProvisionalIds.set(sessionId, provisionalId);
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
      qc.setQueryData<TrailEntry[]>(chatKeys.liveTrail(sessionId), []);
      qc.setQueryData<ToolCallEntry[]>(chatKeys.liveToolCalls(sessionId), []);

      return { optimisticId, provisionalId, sessionId };
    },

    onError: (err, { sessionId }, context) => {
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
  provisionalId: string;
  sessionId: string;
}

const pendingProvisionalIds = new Map<string, string>();

export function useResumeMutation() {
  const qc = useQueryClient();
  return useMutation<
    WsTurnResult,
    Error,
    { sessionId: string; userResponse: string },
    ResumeContext
  >({
    mutationFn: async ({ sessionId, userResponse }) => {
      const provisionalId = pendingProvisionalIds.get(sessionId)
        ?? `prov-${crypto.randomUUID()}`;
      pendingProvisionalIds.delete(sessionId);
      return runWsTurn(
        qc,
        sessionId,
        { type: "resume", user_response: userResponse },
        provisionalId,
      );
    },

    onMutate: async ({ sessionId, userResponse }) => {
      await qc.cancelQueries({ queryKey: chatKeys.history(sessionId) });

      const optimisticId = `opt-${crypto.randomUUID()}`;
      const provisionalId = `prov-${crypto.randomUUID()}`;
      pendingProvisionalIds.set(sessionId, provisionalId);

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
      qc.setQueryData<TrailEntry[]>(chatKeys.liveTrail(sessionId), []);

      return { optimisticId, provisionalId, sessionId };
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
