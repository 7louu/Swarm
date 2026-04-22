"use client";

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
    <aside
      aria-label="Conversations"
      className={cn(
        "flex h-full flex-col border-r border-border bg-sidebar text-sidebar-foreground",
        collapsed ? "w-14" : "w-64",
        "transition-[width] duration-200 ease-out",
        className
      )}
    >
      {/* Header */}
      <div
        className={cn(
          "flex items-center gap-2 border-b border-sidebar-border",
          collapsed ? "justify-center px-2 py-3" : "justify-between px-3 py-3"
        )}
      >
        {!collapsed ? (
          <span className="font-heading text-sm font-semibold tracking-tight">
            Swarm
          </span>
        ) : null}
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
      <div className={cn(collapsed ? "px-2 py-2" : "px-3 py-2")}>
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
          <Plus className="h-4 w-4" aria-hidden="true" />
          {!collapsed ? <span>New chat</span> : null}
        </Button>
      </div>

      {/* Session list */}
      <ScrollArea className="flex-1 min-h-0">
        <nav
          aria-label="Recent conversations"
          className={cn("flex flex-col gap-1", collapsed ? "px-2 py-1" : "px-2 py-1")}
        >
          {isLoading ? (
            <div className="px-3 py-6 text-xs text-muted-foreground">
              {collapsed ? null : "Loading…"}
            </div>
          ) : !sessions || sessions.length === 0 ? (
            collapsed ? null : (
              <div className="px-3 py-6 text-xs text-muted-foreground">
                No conversations yet.
              </div>
            )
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
          "mt-auto flex items-center gap-2 border-t border-sidebar-border",
          collapsed ? "flex-col px-2 py-3" : "justify-between px-3 py-3"
        )}
      >
        {!collapsed ? (
          <div className="flex min-w-0 flex-col">
            <span className="truncate text-xs font-medium">
              {user?.display_name ?? user?.email ?? "Signed out"}
            </span>
            {user?.email && user.display_name ? (
              <span className="truncate text-xs text-muted-foreground">
                {user.email}
              </span>
            ) : null}
          </div>
        ) : null}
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
    </aside>
  );
}
