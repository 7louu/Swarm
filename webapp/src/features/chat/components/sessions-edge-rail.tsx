"use client";

import { AnimatePresence, motion } from "framer-motion";
import { MessagesSquare, Plus, Search, X } from "lucide-react";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import {
  useCreateSessionMutation,
  useDeleteSessionMutation,
  useRenameSessionMutation,
  useSessionsQuery,
} from "../queries";
import { useChatUIStore } from "../stores/chat-ui-store";
import type { ChatSession } from "@/types";
import { SessionListItem } from "./session-list-item";

// Group labels mirror Gmail / Linear: Today / Yesterday / This week / Older.
interface SessionGroup {
  label: string;
  items: ChatSession[];
}

function groupSessions(sessions: readonly ChatSession[]): SessionGroup[] {
  const now = new Date();
  const startOfToday = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate()
  );
  const startOfYesterday = new Date(startOfToday);
  startOfYesterday.setDate(startOfYesterday.getDate() - 1);
  const startOfWeek = new Date(startOfToday);
  startOfWeek.setDate(startOfWeek.getDate() - 6);

  const today: ChatSession[] = [];
  const yesterday: ChatSession[] = [];
  const week: ChatSession[] = [];
  const older: ChatSession[] = [];

  for (const s of sessions) {
    const d = new Date(s.created_at);
    if (d >= startOfToday) today.push(s);
    else if (d >= startOfYesterday) yesterday.push(s);
    else if (d >= startOfWeek) week.push(s);
    else older.push(s);
  }

  return [
    { label: "Today", items: today },
    { label: "Yesterday", items: yesterday },
    { label: "This week", items: week },
    { label: "Older", items: older },
  ].filter((g) => g.items.length > 0);
}

/**
 * Floating, overlay-only replacement for the old pinned conversation sidebar.
 *
 * Two surfaces:
 *   * A slim hover affordance pinned to the left edge mid-screen.
 *   * A 320px drawer that slides in over the chat when opened. It does not
 *     reserve layout width, so the main chat column remains centered and
 *     uncluttered when the drawer is closed.
 */
export function SessionsEdgeRail() {
  const isOpen = useChatUIStore((s) => s.isSessionsDrawerOpen);
  const setOpen = useChatUIStore((s) => s.setSessionsDrawerOpen);
  const setPaletteOpen = useChatUIStore((s) => s.setCommandPaletteOpen);

  const { data: sessions, isLoading } = useSessionsQuery();
  const createSession = useCreateSessionMutation();
  const deleteSession = useDeleteSessionMutation();
  const renameSession = useRenameSessionMutation();

  const router = useRouter();
  const params = useParams<{ sessionId?: string }>();
  const activeSessionId = params?.sessionId ?? null;

  const [query, setQuery] = useState("");
  const searchRef = useRef<HTMLInputElement>(null);

  const handleClose = useCallback(() => {
    setQuery("");
    setOpen(false);
  }, [setOpen]);

  // Focus search when the drawer opens.
  useEffect(() => {
    if (!isOpen) return;
    const id = window.requestAnimationFrame(() => {
      searchRef.current?.focus();
    });
    return () => window.cancelAnimationFrame(id);
  }, [isOpen]);

  // Escape closes.
  useEffect(() => {
    if (!isOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") handleClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isOpen, handleClose]);

  const filtered = useMemo(() => {
    if (!sessions) return [];
    const q = query.trim().toLowerCase();
    if (!q) return sessions;
    return sessions.filter((s) => {
      const title = (s.title ?? `Chat ${s.session_id.slice(0, 6)}`).toLowerCase();
      return title.includes(q);
    });
  }, [sessions, query]);

  const groups = useMemo(() => groupSessions(filtered), [filtered]);

  const handleNewChat = async () => {
    const session = await createSession.mutateAsync(undefined);
    router.push(`/chat/${session.session_id}`);
    handleClose();
  };

  const handleSelect = (id: string) => {
    router.push(`/chat/${id}`);
    handleClose();
  };

  const handleDelete = async (id: string) => {
    await deleteSession.mutateAsync(id);
    if (activeSessionId === id) router.push("/chat");
  };

  const handleRename = (id: string, title: string) => {
    renameSession.mutate({ sessionId: id, title });
  };

  return (
    <>
      {/* Edge affordance. Always visible on md+, hidden on mobile where the
          command palette + island submenu cover the same need. */}
      <button
        type="button"
        aria-label="Open conversations"
        aria-expanded={isOpen}
        onClick={() => setOpen(true)}
        className={cn(
          "group fixed left-2 top-1/2 z-30 hidden -translate-y-1/2 md:flex",
          "h-20 w-7 items-center justify-center rounded-full",
          "border border-border/60 bg-card/80 shadow-sm backdrop-blur-md",
          "text-muted-foreground transition-colors hover:text-foreground hover:bg-card",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          isOpen ? "opacity-0 pointer-events-none" : "opacity-100"
        )}
      >
        <MessagesSquare className="h-4 w-4" aria-hidden="true" />
      </button>

      <AnimatePresence>
        {isOpen ? (
          <>
            <motion.div
              key="sessions-scrim"
              role="presentation"
              aria-hidden="true"
              onClick={handleClose}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.15 }}
              className="fixed inset-0 z-40 bg-background/40 supports-backdrop-filter:backdrop-blur-[2px]"
            />
            <motion.aside
              key="sessions-drawer"
              role="dialog"
              aria-modal="true"
              aria-label="Conversations"
              initial={{ x: -340, opacity: 0 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ x: -340, opacity: 0 }}
              transition={{ duration: 0.22, ease: [0.32, 0.72, 0, 1] }}
              className={cn(
                "fixed left-3 top-24 bottom-4 z-50 w-[320px]",
                "flex flex-col overflow-hidden rounded-2xl",
                "border border-border/60 bg-card/95 shadow-2xl backdrop-blur-md"
              )}
            >
              <div className="flex items-center gap-2 border-b border-border/60 px-3 py-3">
                <MessagesSquare
                  className="h-4 w-4 text-muted-foreground"
                  aria-hidden="true"
                />
                <p className="flex-1 text-sm font-semibold">Conversations</p>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  onClick={handleClose}
                  aria-label="Close conversations"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>

              <div className="flex shrink-0 flex-col gap-2 border-b border-border/60 px-3 py-3">
                <div className="relative">
                  <Search
                    className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground"
                    aria-hidden="true"
                  />
                  <Input
                    ref={searchRef}
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Search conversations…"
                    aria-label="Search conversations"
                    className="h-8 pl-8 text-sm"
                  />
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    size="sm"
                    onClick={handleNewChat}
                    disabled={createSession.isPending}
                    className="flex-1 justify-center gap-2"
                  >
                    <Plus className="h-4 w-4" aria-hidden="true" />
                    New chat
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      handleClose();
                      setPaletteOpen(true);
                    }}
                    aria-label="Open command palette"
                    className="gap-1 px-2"
                  >
                    <kbd className="rounded border border-border/60 px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
                      Ctrl K
                    </kbd>
                  </Button>
                </div>
              </div>

              <ScrollArea className="min-h-0 flex-1">
                <div className="flex flex-col gap-3 px-2 py-3">
                  {isLoading ? (
                    <div className="flex flex-col gap-2 px-2">
                      <Skeleton className="mx-1 h-3 w-16 rounded" />
                      {Array.from({ length: 4 }).map((_, i) => (
                        <div
                          key={i}
                          className="flex items-center gap-3 rounded-lg px-2 py-2"
                        >
                          <Skeleton className="h-7 w-7 shrink-0 rounded-md" />
                          <div className="flex min-w-0 flex-1 flex-col gap-1.5">
                            <Skeleton className="h-3 w-3/4 rounded" />
                            <Skeleton className="h-2.5 w-1/3 rounded" />
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : groups.length === 0 ? (
                    <div className="flex flex-col items-center gap-2 px-3 py-10 text-center">
                      <MessagesSquare
                        className="h-6 w-6 text-muted-foreground/60"
                        aria-hidden="true"
                      />
                      <p className="text-xs font-medium text-foreground">
                        {query
                          ? "No conversations match"
                          : "No conversations yet"}
                      </p>
                      <p className="text-[11px] text-muted-foreground">
                        {query
                          ? "Try a different search term."
                          : "Start a new chat to see it appear here."}
                      </p>
                    </div>
                  ) : (
                    groups.map((g) => (
                      <div key={g.label} className="flex flex-col gap-1">
                        <div className="px-3 py-1 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
                          {g.label}
                        </div>
                        {g.items.map((s) => (
                          <SessionListItem
                            key={s.session_id}
                            sessionId={s.session_id}
                            createdAt={s.created_at}
                            title={s.title ?? undefined}
                            isActive={s.session_id === activeSessionId}
                            onSelect={() => handleSelect(s.session_id)}
                            onDelete={() => handleDelete(s.session_id)}
                            onRename={(title) =>
                              handleRename(s.session_id, title)
                            }
                          />
                        ))}
                      </div>
                    ))
                  )}
                </div>
              </ScrollArea>
            </motion.aside>
          </>
        ) : null}
      </AnimatePresence>
    </>
  );
}
