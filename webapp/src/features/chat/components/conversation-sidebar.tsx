"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronLeft, LogOut, PanelLeft, Plus, Settings, User } from "lucide-react";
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

/** Derives up-to-2-letter initials from a display name or email. */
function getInitials(nameOrEmail: string | null | undefined): string {
  if (!nameOrEmail) return "?";
  // For emails, work with the local part before @
  const atIdx = nameOrEmail.indexOf("@");
  const local = atIdx > -1 ? nameOrEmail.slice(0, atIdx) : nameOrEmail;
  // Split on whitespace, dots, hyphens, or underscores
  const parts = local.trim().split(/[\s._-]+/).filter(Boolean);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return local.slice(0, 2).toUpperCase();
}

interface UserProfileButtonProps {
  collapsed: boolean;
  displayName: string | null | undefined;
  email: string | null | undefined;
  avatarSeed: string | null | undefined;
  avatarStyle: string | null | undefined;
  onSignOut: () => void;
}

function UserProfileButton({
  collapsed,
  displayName,
  email,
  avatarSeed,
  avatarStyle,
  onSignOut,
}: UserProfileButtonProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const initials = getInitials(displayName ?? email);
  const avatarUrl =
    avatarSeed && avatarStyle
      ? `https://api.dicebear.com/9.x/${avatarStyle}/svg?seed=${encodeURIComponent(avatarSeed)}`
      : null;

  // Close when clicking outside
  useEffect(() => {
    if (!open) return;
    function handlePointerDown(e: PointerEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("pointerdown", handlePointerDown);
    return () => document.removeEventListener("pointerdown", handlePointerDown);
  }, [open]);

  return (
    <div ref={containerRef} className="relative w-full">
      {/* Trigger button */}
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-label="User profile"
        title="User profile"
        className={cn(
          "flex w-full items-center rounded-lg px-2 py-1.5 text-left transition-colors",
          "hover:bg-sidebar-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          collapsed ? "justify-center" : "gap-2.5"
        )}
      >
        {/* Avatar circle */}
        <span
          className={cn(
            "inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full",
            "bg-primary/15 text-primary font-semibold select-none",
            collapsed ? "h-7 w-7 text-[11px]" : "h-7 w-7 text-[11px]"
          )}
        >
          {avatarUrl ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={avatarUrl}
              alt=""
              className="h-full w-full object-cover"
              draggable={false}
            />
          ) : (
            initials
          )}
        </span>

        {/* Name — only in expanded state */}
        <AnimatePresence initial={false}>
          {!collapsed && (
            <motion.span
              key="profile-name"
              initial={{ opacity: 0 }}
              animate={FADE_IN}
              exit={FADE_OUT}
              className="min-w-0 truncate text-xs font-medium"
            >
              {displayName ?? email ?? "Account"}
            </motion.span>
          )}
        </AnimatePresence>
      </button>

      {/* Popover menu */}
      <AnimatePresence>
        {open && (
          <motion.div
            key="profile-menu"
            initial={{ opacity: 0, y: 8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.96 }}
            transition={{ duration: 0.2, ease: [0.4, 0, 0.2, 1] }}
            className={cn(
              "absolute z-50 w-56 rounded-xl border border-border bg-popover shadow-lg",
              "bottom-full mb-2",
              collapsed ? "left-0" : "left-0"
            )}
          >
            {/* Identity header */}
            <div className="flex items-center gap-3 border-b border-border px-4 py-3">
              <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary/15 text-sm font-semibold text-primary select-none">
                {initials}
              </span>
              <div className="min-w-0 flex-1">
                {displayName && (
                  <p className="truncate text-sm font-medium leading-tight">
                    {displayName}
                  </p>
                )}
                {email && (
                  <p className="truncate text-xs text-muted-foreground leading-tight mt-0.5">
                    {email}
                  </p>
                )}
              </div>
            </div>

            {/* Menu items */}
            <div className="p-1.5">
              <Link
                href="/settings/preferences"
                onClick={() => setOpen(false)}
                className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <Settings className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                Settings
              </Link>
              <Link
                href="/settings/profile"
                onClick={() => setOpen(false)}
                className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <User className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
                Profile
              </Link>
            </div>

            <div className="border-t border-border p-1.5">
              <button
                type="button"
                onClick={() => { setOpen(false); onSignOut(); }}
                className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm text-destructive transition-colors hover:bg-destructive/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                Sign out
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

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
  const { user, logout, refresh } = useAuth();
  const { data: sessions, isLoading } = useSessionsQuery();
  const createSession = useCreateSessionMutation();
  const deleteSession = useDeleteSessionMutation();
  const renameSession = useRenameSessionMutation();

  const router = useRouter();
  const params = useParams<{ sessionId?: string }>();
  const activeSessionId = params?.sessionId ?? null;
  const setMobileSidebarOpen = useChatUIStore((s) => s.setMobileSidebarOpen);

  // If SSR hydration missed the user (e.g. first run before cookie propagated),
  // fetch /me on mount so the avatar/name show up without a full reload.
  useEffect(() => {
    if (!user) {
      void refresh();
    }
    // Intentionally run only once per mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleNewChat = async () => {
    const session = await createSession.mutateAsync(undefined);
    router.push(`/chat/${session.session_id}`);
    setMobileSidebarOpen(false);
  };

  const handleSelect = (id: string) => {
    router.push(`/chat/${id}`);
    setMobileSidebarOpen(false);
  };

  const handleDelete = async (id: string) => {
    await deleteSession.mutateAsync(id);
    if (activeSessionId === id) {
      router.push("/chat");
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
      <div className="mt-auto shrink-0 border-t border-sidebar-border px-2 py-2">
        {collapsed ? (
          // Collapsed: theme toggle above avatar
          <div className="flex flex-col items-center gap-1">
            <ThemeToggle />
            <UserProfileButton
              collapsed={collapsed}
              displayName={user?.display_name}
              email={user?.email}
              avatarSeed={user?.avatar_seed}
              avatarStyle={user?.avatar_style}
              onSignOut={logout}
            />
          </div>
        ) : (
          // Expanded: avatar + name on the left, theme toggle on the right
          <div className="flex items-center gap-1">
            <div className="min-w-0 flex-1">
              <UserProfileButton
                collapsed={collapsed}
                displayName={user?.display_name}
                email={user?.email}
                avatarSeed={user?.avatar_seed}
                avatarStyle={user?.avatar_style}
                onSignOut={logout}
              />
            </div>
            <ThemeToggle />
          </div>
        )}
      </div>
    </motion.aside>
  );
}

