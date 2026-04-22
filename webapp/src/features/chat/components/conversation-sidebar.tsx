"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ChevronLeft, LogOut, PanelLeft, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ThemeToggle } from "@/components/theme-toggle";
import { useAuth } from "@/hooks/use-auth";
import { cn } from "@/lib/utils";
import { useChatUIStore } from "../stores/chat-ui-store";
import {
  useCreateSessionMutation,
  useDeleteSessionMutation,
  useRenameSessionMutation,
  useSessionsQuery,
} from "../queries";
import { SessionListItem } from "./session-list-item";

const FADE_IN = { opacity: 1, transition: { delay: 0.13, duration: 0.15 } };
const FADE_OUT = { opacity: 0, transition: { duration: 0.08 } };

interface ConversationSidebarProps {
  /** When true, render collapsed icon-rail layout. */
  collapsed?: boolean;
  /** Called when the user taps the collapse chevron. */
  onToggleCollapsed?: () => void;
  className?: string;
}

export function ConversationSidebar({
  collapsed = false,
  onToggleCollapsed,
  className,
}: ConversationSidebarProps) {
  const { user, logout } = useAuth();
  const { data: sessions, isLoading } = useSessionsQuery();
  const createSession = useCreateSessionMutation();
  const deleteSession = useDeleteSessionMutation();
  const renameSession = useRenameSessionMutation();

  const activeSessionId = useChatUIStore((s) => s.activeSessionId);
  const setActiveSessionId = useChatUIStore((s) => s.setActiveSessionId);
  const setMobileSidebarOpen = useChatUIStore((s) => s.setMobileSidebarOpen);

  const handleNewChat = async () => {
    const session = await createSession.mutateAsync(undefined);
    setActiveSessionId(session.session_id);
    setMobileSidebarOpen(false);
  };

  const handleSelect = (id: string) => {
    setActiveSessionId(id);
    setMobileSidebarOpen(false);
  };

  const handleDelete = async (id: string) => {
    await deleteSession.mutateAsync(id);
    if (activeSessionId === id) {
      setActiveSessionId(null);
    }
  };

  const handleRename = (id: string, title: string) => {
    renameSession.mutate({ sessionId: id, title });
  };

  return (
    <motion.aside
      aria-label="Conversations"
      initial={false}
      animate={{ width: collapsed ? 56 : 256 }}
      transition={{ duration: 0.28, ease: [0.4, 0, 0.2, 1] }}
      className={cn(
        "flex h-full flex-col overflow-hidden border-r border-border bg-sidebar text-sidebar-foreground",
        className
      )}
    >
      {/* Header */}
      <div
        className={cn(
          "flex shrink-0 items-center gap-2 border-b border-sidebar-border",
          collapsed ? "justify-center px-2 py-3" : "justify-between px-3 py-3"
        )}
      >
        <AnimatePresence initial={false}>
          {!collapsed ? (
            <motion.span
              key="wordmark"
              initial={{ opacity: 0 }}
              animate={FADE_IN}
              exit={FADE_OUT}
              className="font-heading text-sm font-semibold tracking-tight"
            >
              Swarm
            </motion.span>
          ) : null}
        </AnimatePresence>
        {onToggleCollapsed ? (
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={onToggleCollapsed}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <PanelLeft className="h-4 w-4" aria-hidden="true" />
            ) : (
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            )}
          </Button>
        ) : null}
      </div>

      {/* New chat */}
      <div className={cn("shrink-0", collapsed ? "px-2 py-2" : "px-3 py-2")}>
        <Button
          type="button"
          variant="outline"
          size={collapsed ? "icon-sm" : "sm"}
          onClick={handleNewChat}
          disabled={createSession.isPending}
          aria-label="New chat"
          title="New chat"
          className={cn(collapsed ? "w-full" : "w-full justify-start gap-2")}
        >
          <Plus className="h-4 w-4 shrink-0" aria-hidden="true" />
          <AnimatePresence initial={false}>
            {!collapsed ? (
              <motion.span
                key="new-chat-label"
                initial={{ opacity: 0 }}
                animate={FADE_IN}
                exit={FADE_OUT}
              >
                New chat
              </motion.span>
            ) : null}
          </AnimatePresence>
        </Button>
      </div>

      {/* Session list */}
      <ScrollArea className="min-h-0 flex-1">
        <nav aria-label="Recent conversations" className="flex flex-col gap-1 px-2 py-1">
          {isLoading ? (
            <AnimatePresence initial={false}>
              {!collapsed ? (
                <motion.div
                  key="loading"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0, transition: { duration: 0.08 } }}
                  className="px-3 py-6 text-xs text-muted-foreground"
                >
                  Loading…
                </motion.div>
              ) : null}
            </AnimatePresence>
          ) : !sessions || sessions.length === 0 ? (
            <AnimatePresence initial={false}>
              {!collapsed ? (
                <motion.div
                  key="empty"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0, transition: { duration: 0.08 } }}
                  className="px-3 py-6 text-xs text-muted-foreground"
                >
                  No conversations yet.
                </motion.div>
              ) : null}
            </AnimatePresence>
          ) : (
            sessions.map((s) => (
              <SessionListItem
                key={s.session_id}
                sessionId={s.session_id}
                createdAt={s.created_at}
                title={s.title ?? undefined}
                isActive={s.session_id === activeSessionId}
                isCollapsed={collapsed}
                onSelect={() => handleSelect(s.session_id)}
                onDelete={() => handleDelete(s.session_id)}
                onRename={(title) => handleRename(s.session_id, title)}
              />
            ))
          )}
        </nav>
      </ScrollArea>

      {/* Footer */}
      <div
        className={cn(
          "mt-auto flex shrink-0 items-center gap-2 border-t border-sidebar-border",
          collapsed ? "flex-col px-2 py-3" : "justify-between px-3 py-3"
        )}
      >
        <AnimatePresence initial={false}>
          {!collapsed ? (
            <motion.div
              key="user-info"
              initial={{ opacity: 0 }}
              animate={FADE_IN}
              exit={FADE_OUT}
              className="flex min-w-0 flex-col"
            >
              <span className="truncate text-xs font-medium">
                {user?.display_name ?? user?.email ?? "Signed out"}
              </span>
              {user?.email && user.display_name ? (
                <span className="truncate text-xs text-muted-foreground">
                  {user.email}
                </span>
              ) : null}
            </motion.div>
          ) : null}
        </AnimatePresence>
        <div className={cn("flex items-center gap-1", collapsed && "flex-col")}>
          <ThemeToggle />
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={logout}
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </div>
    </motion.aside>
  );
}

