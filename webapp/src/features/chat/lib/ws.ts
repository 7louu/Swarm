import { apiUrl } from "@/lib/api";

export interface WsEvent {
  event: string;
  data: unknown;
}

interface PoolEntry {
  ws: WebSocket;
  pendingFrames: WsEvent[];
  pendingResolver: ((ev: WsEvent | null) => void) | null;
  closed: boolean;
}

const wsPool = new Map<string, PoolEntry>();

function buildWsUrl(sessionId: string): string {
  const httpUrl = apiUrl(`/api/chat/ws/${encodeURIComponent(sessionId)}`);
  if (httpUrl.startsWith("http://")) {
    return "ws://" + httpUrl.slice("http://".length);
  }
  if (httpUrl.startsWith("https://")) {
    return "wss://" + httpUrl.slice("https://".length);
  }
  if (typeof window === "undefined") {
    throw new Error("WebSocket cannot be opened outside the browser");
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}${httpUrl}`;
}

async function openSocket(sessionId: string): Promise<PoolEntry> {
  const url = buildWsUrl(sessionId);
  const ws = new WebSocket(url);

  const entry: PoolEntry = {
    ws,
    pendingFrames: [],
    pendingResolver: null,
    closed: false,
  };

  ws.onmessage = (msgEvent) => {
    let parsed: WsEvent | null = null;
    try {
      parsed = JSON.parse(msgEvent.data as string) as WsEvent;
    } catch {
      return;
    }
    if (!parsed) return;
    if (entry.pendingResolver) {
      const resolve = entry.pendingResolver;
      entry.pendingResolver = null;
      resolve(parsed);
    } else {
      entry.pendingFrames.push(parsed);
    }
  };

  ws.onclose = () => {
    entry.closed = true;
    if (entry.pendingResolver) {
      const resolve = entry.pendingResolver;
      entry.pendingResolver = null;
      resolve(null);
    }
    if (wsPool.get(sessionId) === entry) {
      wsPool.delete(sessionId);
    }
  };

  ws.onerror = () => {
    // Errors are surfaced via `onclose`; we don't try to recover here.
  };

  await new Promise<void>((resolve, reject) => {
    ws.onopen = () => resolve();
    const prevClose = ws.onclose;
    ws.onclose = (closeEvent) => {
      if (typeof prevClose === "function") {
        prevClose.call(ws, closeEvent);
      }
      if (closeEvent.code !== 1000) {
        reject(
          Object.assign(
            new Error(closeEvent.reason || "WebSocket closed before open"),
            { code: closeEvent.code }
          )
        );
      }
    };
  });

  return entry;
}

async function getOrCreateWs(sessionId: string): Promise<PoolEntry> {
  const existing = wsPool.get(sessionId);
  if (existing && !existing.closed && existing.ws.readyState === WebSocket.OPEN) {
    return existing;
  }
  if (existing) {
    wsPool.delete(sessionId);
  }
  const entry = await openSocket(sessionId);
  wsPool.set(sessionId, entry);
  return entry;
}

function readNextFrame(entry: PoolEntry): Promise<WsEvent | null> {
  if (entry.pendingFrames.length > 0) {
    return Promise.resolve(entry.pendingFrames.shift() ?? null);
  }
  if (entry.closed) {
    return Promise.resolve(null);
  }
  return new Promise<WsEvent | null>((resolve) => {
    entry.pendingResolver = resolve;
  });
}

export interface SendTurnInput {
  sessionId: string;
  payload: Record<string, unknown>;
  signal?: AbortSignal;
}

export async function* openWsStream(
  input: SendTurnInput
): AsyncGenerator<WsEvent> {
  const entry = await getOrCreateWs(input.sessionId);

  if (input.signal?.aborted) {
    sendStop(input.sessionId);
    return;
  }
  const onAbort = () => {
    sendStop(input.sessionId);
    if (entry.pendingResolver) {
      const resolve = entry.pendingResolver;
      entry.pendingResolver = null;
      resolve(null);
    }
  };
  input.signal?.addEventListener("abort", onAbort, { once: true });

  try {
    entry.ws.send(JSON.stringify(input.payload));

    while (true) {
      const frame = await readNextFrame(entry);
      if (frame === null) return;

      if (frame.event === "ping") {
        try {
          entry.ws.send(JSON.stringify({ type: "pong" }));
        } catch {
          // If send fails the socket is already closing; loop will exit.
        }
        continue;
      }

      yield frame;

      if (
        frame.event === "done" ||
        frame.event === "interrupt" ||
        frame.event === "error"
      ) {
        return;
      }
    }
  } finally {
    input.signal?.removeEventListener("abort", onAbort);
  }
}

export function sendStop(sessionId: string): boolean {
  const entry = wsPool.get(sessionId);
  if (!entry || entry.closed || entry.ws.readyState !== WebSocket.OPEN) {
    return false;
  }
  try {
    entry.ws.send(JSON.stringify({ type: "stop" }));
    return true;
  } catch {
    return false;
  }
}

export async function sendDismiss(sessionId: string): Promise<boolean> {
  let entry: PoolEntry;
  try {
    entry = await getOrCreateWs(sessionId);
  } catch {
    return false;
  }
  if (entry.closed || entry.ws.readyState !== WebSocket.OPEN) {
    return false;
  }
  try {
    entry.ws.send(JSON.stringify({ type: "dismiss" }));
  } catch {
    return false;
  }
  while (true) {
    const frame = await readNextFrame(entry);
    if (frame === null) return true; // socket closed cleanly
    if (frame.event === "ping") {
      try {
        entry.ws.send(JSON.stringify({ type: "pong" }));
      } catch {
        return true;
      }
      continue;
    }
    if (
      frame.event === "done" ||
      frame.event === "error" ||
      frame.event === "interrupt"
    ) {
      return true;
    }
  }
}

export function closeSessionWs(sessionId: string): void {
  const entry = wsPool.get(sessionId);
  if (!entry) return;
  wsPool.delete(sessionId);
  try {
    entry.ws.close(1000, "client closed");
  } catch {
    // ignore
  }
}

export function isWsOpen(sessionId: string): boolean {
  const entry = wsPool.get(sessionId);
  return Boolean(entry && !entry.closed && entry.ws.readyState === WebSocket.OPEN);
}
