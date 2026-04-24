"use client";

import { Command } from "cmdk";
import { AnimatePresence, motion } from "framer-motion";
import {
  Crown,
  Home,
  LogOut,
  MessageSquare,
  Plus,
  Settings,
  Shield,
  ShieldCheck,
  User as UserIcon,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo } from "react";
import { useAuth } from "@/hooks/use-auth";
import { AGENT_META } from "@/features/chat/lib/agent-meta";
import {
  useCreateSessionMutation,
  useSessionsQuery,
} from "@/features/chat/queries";
import { useChatUIStore } from "@/features/chat/stores/chat-ui-store";
import { formatSessionDate } from "@/features/chat/lib/message-utils";
import { cn } from "@/lib/utils";
import type { AgentName } from "@/types";

const HUB_AGENTS: readonly AgentName[] = [
  "tech_support",
  "sales",
  "project_manager",
  "marketing",
];

/**
 * Global command palette. Mounted once in the root (app) layout so Ctrl+K /
 * Cmd+K works on every authenticated page.
 *
 * Sections:
 *   * Jump to conversation — fuzzy search across session titles.
 *   * New chat with agent — direct links to start a chat seeded to an agent.
 *   * Navigate — top-level routes (role-gated).
 *   * Account — sign out.
 */
export function CommandPalette() {
  const router = useRouter();
  const { user, logout } = useAuth();

  const isOpen = useChatUIStore((s) => s.isCommandPaletteOpen);
  const setOpen = useChatUIStore((s) => s.setCommandPaletteOpen);
  const toggleOpen = useChatUIStore((s) => s.toggleCommandPalette);

  const { data: sessions } = useSessionsQuery();
  const createSession = useCreateSessionMutation();

  // Global keyboard shortcut: Ctrl+K / Cmd+K toggles.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.key === "k" || e.key === "K") && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        toggleOpen();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggleOpen]);

  const close = useCallback(() => setOpen(false), [setOpen]);

  const go = useCallback(
    (href: string) => {
      close();
      router.push(href);
    },
    [close, router]
  );

  const newChat = useCallback(async () => {
    const session = await createSession.mutateAsync(undefined);
    close();
    router.push(`/chat/${session.session_id}`);
  }, [createSession, close, router]);

  const role = user?.role;
  const canAdmin = role === "admin" || role === "super_admin";
  const canSuper = role === "super_admin";

  const sessionList = useMemo(
    () => (sessions ?? []).slice(0, 30),
    [sessions]
  );

  return (
    <AnimatePresence>
      {isOpen ? (
        <>
          <motion.div
            key="palette-scrim"
            role="presentation"
            aria-hidden="true"
            onClick={close}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.12 }}
            className="fixed inset-0 z-[60] bg-black/30 supports-backdrop-filter:backdrop-blur-sm"
          />
          <motion.div
            key="palette-panel"
            role="dialog"
            aria-modal="true"
            aria-label="Command palette"
            initial={{ opacity: 0, y: -8, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.98 }}
            transition={{ duration: 0.15, ease: "easeOut" }}
            className={cn(
              "fixed left-1/2 top-[18vh] z-[70] w-[min(640px,calc(100vw-2rem))] -translate-x-1/2",
              "overflow-hidden rounded-2xl border border-border/60 bg-card/95 shadow-2xl backdrop-blur-md"
            )}
          >
            <Command
              label="Command palette"
              className="flex flex-col"
              shouldFilter
            >
              <Command.Input
                placeholder="Jump to a conversation, start a new chat, or navigate…"
                className={cn(
                  "h-12 w-full border-b border-border/60 bg-transparent px-4",
                  "text-sm outline-none placeholder:text-muted-foreground"
                )}
                autoFocus
              />
              <Command.List className="max-h-[60vh] overflow-y-auto p-2">
                <Command.Empty className="px-3 py-6 text-center text-sm text-muted-foreground">
                  No results.
                </Command.Empty>

                {sessionList.length > 0 ? (
                  <Command.Group
                    heading="Jump to conversation"
                    className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:pt-2 [&_[cmdk-group-heading]]:text-[10px] [&_[cmdk-group-heading]]:font-semibold [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:tracking-wide [&_[cmdk-group-heading]]:text-muted-foreground"
                  >
                    {sessionList.map((s) => {
                      const label =
                        s.title ?? `Chat ${s.session_id.slice(0, 6)}`;
                      return (
                        <PaletteItem
                          key={s.session_id}
                          value={`conv ${label} ${s.session_id}`}
                          onSelect={() => go(`/chat/${s.session_id}`)}
                          icon={<MessageSquare className="h-4 w-4" />}
                          label={label}
                          hint={formatSessionDate(s.created_at)}
                        />
                      );
                    })}
                  </Command.Group>
                ) : null}

                <Command.Group
                  heading="Start a new chat"
                  className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:pt-2 [&_[cmdk-group-heading]]:text-[10px] [&_[cmdk-group-heading]]:font-semibold [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:tracking-wide [&_[cmdk-group-heading]]:text-muted-foreground"
                >
                  <PaletteItem
                    value="new chat blank"
                    onSelect={newChat}
                    icon={<Plus className="h-4 w-4" />}
                    label="New chat"
                    hint="Router picks the agent"
                  />
                  {HUB_AGENTS.map((a) => {
                    const meta = AGENT_META[a];
                    return (
                      <PaletteItem
                        key={a}
                        value={`new chat ${meta.firstName} ${meta.label}`}
                        onSelect={() => go(`/chat?agent=${a}`)}
                        icon={
                          <span
                            className="inline-flex h-4 w-4 items-center justify-center rounded-full text-[9px] font-semibold text-white"
                            style={{ backgroundColor: meta.accentHex }}
                          >
                            {meta.initial}
                          </span>
                        }
                        label={`Chat with ${meta.firstName}`}
                        hint={meta.role}
                      />
                    );
                  })}
                </Command.Group>

                <Command.Group
                  heading="Navigate"
                  className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:pt-2 [&_[cmdk-group-heading]]:text-[10px] [&_[cmdk-group-heading]]:font-semibold [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:tracking-wide [&_[cmdk-group-heading]]:text-muted-foreground"
                >
                  <PaletteItem
                    value="home"
                    onSelect={() => go("/home")}
                    icon={<Home className="h-4 w-4" />}
                    label="Home"
                  />
                  <PaletteItem
                    value="chat"
                    onSelect={() => go("/chat")}
                    icon={<MessageSquare className="h-4 w-4" />}
                    label="Chat"
                  />
                  <PaletteItem
                    value="profile settings"
                    onSelect={() => go("/settings/profile")}
                    icon={<UserIcon className="h-4 w-4" />}
                    label="Profile"
                  />
                  <PaletteItem
                    value="preferences settings theme"
                    onSelect={() => go("/settings/preferences")}
                    icon={<Settings className="h-4 w-4" />}
                    label="Preferences"
                  />
                  <PaletteItem
                    value="security settings password"
                    onSelect={() => go("/settings/security")}
                    icon={<Shield className="h-4 w-4" />}
                    label="Security"
                  />
                  {canAdmin ? (
                    <>
                      <PaletteItem
                        value="admin dashboard"
                        onSelect={() => go("/admin")}
                        icon={<ShieldCheck className="h-4 w-4" />}
                        label="Admin dashboard"
                      />
                      <PaletteItem
                        value="users admin"
                        onSelect={() => go("/users")}
                        icon={<ShieldCheck className="h-4 w-4" />}
                        label="Users"
                      />
                    </>
                  ) : null}
                  {canSuper ? (
                    <>
                      <PaletteItem
                        value="roles super admin"
                        onSelect={() => go("/roles")}
                        icon={<Crown className="h-4 w-4" />}
                        label="Roles"
                      />
                      <PaletteItem
                        value="feature flags super"
                        onSelect={() => go("/flags")}
                        icon={<Crown className="h-4 w-4" />}
                        label="Feature flags"
                      />
                    </>
                  ) : null}
                </Command.Group>

                <Command.Group
                  heading="Account"
                  className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:pt-2 [&_[cmdk-group-heading]]:text-[10px] [&_[cmdk-group-heading]]:font-semibold [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:tracking-wide [&_[cmdk-group-heading]]:text-muted-foreground"
                >
                  <PaletteItem
                    value="sign out logout"
                    onSelect={() => {
                      close();
                      void logout();
                    }}
                    icon={
                      <LogOut className="h-4 w-4 text-destructive" />
                    }
                    label="Sign out"
                    destructive
                  />
                </Command.Group>
              </Command.List>
              <div className="flex items-center justify-between border-t border-border/60 px-3 py-2 text-[10px] text-muted-foreground">
                <span>Navigate with arrow keys</span>
                <span className="flex items-center gap-1">
                  <kbd className="rounded border border-border/60 px-1 py-0.5 font-mono">
                    Esc
                  </kbd>
                  to close
                </span>
              </div>
            </Command>
          </motion.div>
        </>
      ) : null}
    </AnimatePresence>
  );
}

interface PaletteItemProps {
  value: string;
  onSelect: () => void;
  icon: React.ReactNode;
  label: string;
  hint?: string;
  destructive?: boolean;
}

function PaletteItem({
  value,
  onSelect,
  icon,
  label,
  hint,
  destructive,
}: PaletteItemProps) {
  return (
    <Command.Item
      value={value}
      onSelect={onSelect}
      className={cn(
        "flex cursor-pointer items-center gap-3 rounded-md px-2.5 py-2 text-sm",
        "data-[selected=true]:bg-muted",
        destructive ? "text-destructive" : ""
      )}
    >
      <span
        className={cn(
          "inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-muted/70",
          destructive ? "text-destructive" : "text-muted-foreground"
        )}
      >
        {icon}
      </span>
      <span className="min-w-0 flex-1 truncate">{label}</span>
      {hint ? (
        <span className="shrink-0 text-[11px] text-muted-foreground">
          {hint}
        </span>
      ) : null}
    </Command.Item>
  );
}
