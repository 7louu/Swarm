"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useRef, useState } from "react";
import { MessageSquare, Plus, Search, ChevronRight } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { cn } from "@/lib/utils";
import { useSessionsQuery } from "@/features/chat/queries";
import { useChatUIStore } from "@/features/chat/stores/chat-ui-store";
import { formatSessionDate } from "@/features/chat/lib/message-utils";
import { UserIslandChip } from "./user-island-chip";
import { NotificationBell } from "@/features/notifications/components/notification-bell";
import {
  NAV_ITEMS,
  hasRole,
  isActiveItem,
  type NavItem,
  type NavChild,
} from "../lib/nav-items";

// Centered, persistent "dynamic island" navigation. Fixed at the top of every
// authenticated page. Items with `children` expand into a dropdown panel on
// hover or keyboard focus. Role-gated items are filtered out before render so
// they never reach the DOM for users who lack the role.
export function IslandNav() {
  const pathname = usePathname();
  const { user } = useAuth();

  // `expandedId` tracks which top-level item (if any) has its submenu open.
  // We open on pointer enter / focus-within, close on leave / blur / Escape.
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const closeTimer = useRef<number | null>(null);

  const visibleItems = NAV_ITEMS.filter((item) =>
    hasRole(user?.role, item.requiredRole)
  );

  const scheduleClose = useCallback(() => {
    if (closeTimer.current) window.clearTimeout(closeTimer.current);
    closeTimer.current = window.setTimeout(() => setExpandedId(null), 120);
  }, []);

  const cancelClose = useCallback(() => {
    if (closeTimer.current) {
      window.clearTimeout(closeTimer.current);
      closeTimer.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      if (closeTimer.current) window.clearTimeout(closeTimer.current);
    };
  }, []);

  // Escape closes any open submenu.
  useEffect(() => {
    if (!expandedId) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setExpandedId(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [expandedId]);

  // Collapse any open submenu when the route changes. Uses the during-render
  // sync pattern (gated on `lastPathname`) to avoid setState in an effect.
  const [lastPathname, setLastPathname] = useState(pathname);
  if (lastPathname !== pathname) {
    setLastPathname(pathname);
    if (expandedId !== null) setExpandedId(null);
  }

  return (
    <div
      className="pointer-events-none fixed inset-x-0 top-4 z-50 flex justify-center px-4"
      aria-label="Primary navigation region"
    >
      <nav
        aria-label="Primary"
        className={cn(
          "pointer-events-auto relative flex items-center gap-1.5",
          "rounded-full border border-border/60 bg-card/80 shadow-lg backdrop-blur-md",
          "py-1 pl-1.5 pr-1"
        )}
        onMouseLeave={scheduleClose}
        onMouseEnter={cancelClose}
      >
        <ul className="flex items-center gap-1">
          {visibleItems.map((item) => {
            const active = isActiveItem(item, pathname);
            const expanded = expandedId === item.id;
            return (
              <IslandNavItem
                key={item.id}
                item={item}
                active={active}
                expanded={expanded}
                onOpen={() => {
                  cancelClose();
                  setExpandedId(item.id);
                }}
                onClose={scheduleClose}
              />
            );
          })}
        </ul>
        <span aria-hidden="true" className="mx-0.5 h-6 w-px bg-border/60" />
        <NotificationBell />
        <UserIslandChip />
      </nav>
    </div>
  );
}

interface IslandNavItemProps {
  item: NavItem;
  active: boolean;
  expanded: boolean;
  onOpen: () => void;
  onClose: () => void;
}

/**
 * Two-column grouped submenu. Left column: group labels. Right column: items
 * for the hovered group. Hover on a group label to reveal its children.
 */
function GroupedSubmenu({
  navChildren,
  onClose,
}: {
  navChildren: NavChild[];
  onClose: () => void;
}) {
  const pathname = usePathname();

  // Derive ordered unique group names
  const groups = Array.from(
    new Map(navChildren.map((c) => [c.group ?? "", c.group ?? ""])).keys()
  ).filter(Boolean);

  const [activeGroup, setActiveGroup] = useState<string | null>(null);

  return (
    <div className="flex flex-col gap-0.5 p-1.5">
      {groups.map((g) => {
        const isActive = activeGroup === g;
        const gItems = navChildren.filter((c) => c.group === g);
        return (
          <div key={g} className="relative">
            <button
              type="button"
              onMouseEnter={() => setActiveGroup(g)}
              onClick={() => setActiveGroup(g)}
              className={cn(
                "flex w-36 items-center justify-between rounded-md px-2.5 py-2",
                "text-left text-sm font-medium transition-colors",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                isActive
                  ? "bg-muted text-foreground"
                  : "text-muted-foreground hover:bg-muted/60 hover:text-foreground"
              )}
            >
              {g}
              <ChevronRight className="h-3.5 w-3.5 shrink-0 opacity-60" aria-hidden="true" />
            </button>

            {isActive && gItems.length > 0 && (
              <div className="absolute left-full top-0 ml-2 flex w-52 flex-col gap-0.5 rounded-xl border border-border/60 bg-card/95 p-2 shadow-xl backdrop-blur-md">
                {gItems.map((child) => {
                  const isChildActive =
                    child.href === "/workspace"
                      ? pathname === child.href
                      : pathname.startsWith(child.href);
                  return (
                    <Link
                      key={child.href}
                      href={child.href}
                      role="menuitem"
                      onClick={onClose}
                      className={cn(
                        "flex flex-col gap-0.5 rounded-md px-3 py-2",
                        "text-sm transition-colors",
                        "hover:bg-muted focus-visible:bg-muted focus-visible:outline-none",
                        isChildActive ? "bg-muted text-foreground" : "text-muted-foreground"
                      )}
                    >
                      <span className="font-medium">{child.label}</span>
                      {child.description ? (
                        <span className="text-xs text-muted-foreground">
                          {child.description}
                        </span>
                      ) : null}
                    </Link>
                  );
                })}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

/**
 * Custom submenu payload for the "Chat" item: surfaces recent sessions,
 * a "New chat" action, and entries that open the sessions drawer or the
 * global command palette.
 */
function ChatSubmenu({ onClose }: { onClose: () => void }) {
  const pathname = usePathname();
  const { data: sessions } = useSessionsQuery();
  const setCommandPaletteOpen = useChatUIStore(
    (s) => s.setCommandPaletteOpen
  );
  const setSessionsDrawerOpen = useChatUIStore(
    (s) => s.setSessionsDrawerOpen
  );
  const recent = (sessions ?? []).slice(0, 5);

  return (
    <div className="flex flex-col">
      <Link
        href="/chat"
        role="menuitem"
        onClick={onClose}
        className="flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors hover:bg-muted focus-visible:bg-muted focus-visible:outline-none"
      >
        <Plus className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
        <span className="font-medium">New chat</span>
      </Link>
      {recent.length > 0 ? (
        <>
          <div className="mt-1 px-3 py-1 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
            Recent
          </div>
          {recent.map((s) => {
            const active = pathname === `/chat/${s.session_id}`;
            const label = s.title ?? `Chat ${s.session_id.slice(0, 6)}`;
            return (
              <Link
                key={s.session_id}
                href={`/chat/${s.session_id}`}
                role="menuitem"
                onClick={onClose}
                className={cn(
                  "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors",
                  "hover:bg-muted focus-visible:bg-muted focus-visible:outline-none",
                  active ? "bg-muted" : ""
                )}
              >
                <MessageSquare
                  className="h-4 w-4 shrink-0 text-muted-foreground"
                  aria-hidden="true"
                />
                <span className="min-w-0 flex-1 truncate">{label}</span>
                <span className="shrink-0 text-[10px] text-muted-foreground">
                  {formatSessionDate(s.created_at)}
                </span>
              </Link>
            );
          })}
        </>
      ) : null}
      <div className="mt-1 border-t border-border/60 p-1">
        <button
          type="button"
          role="menuitem"
          onClick={() => {
            onClose();
            setSessionsDrawerOpen(true);
          }}
          className="flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors hover:bg-muted focus-visible:bg-muted focus-visible:outline-none"
        >
          <MessageSquare
            className="h-4 w-4 text-muted-foreground"
            aria-hidden="true"
          />
          <span className="flex-1 text-left">Browse conversations</span>
        </button>
        <button
          type="button"
          role="menuitem"
          onClick={() => {
            onClose();
            setCommandPaletteOpen(true);
          }}
          className="flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors hover:bg-muted focus-visible:bg-muted focus-visible:outline-none"
        >
          <Search
            className="h-4 w-4 text-muted-foreground"
            aria-hidden="true"
          />
          <span className="flex-1 text-left">Search everything</span>
          <kbd className="rounded border border-border/60 px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
            Ctrl K
          </kbd>
        </button>
      </div>
    </div>
  );
}

function IslandNavItem({
  item,
  active,
  expanded,
  onOpen,
  onClose,
}: IslandNavItemProps) {
  const Icon = item.icon;
  const isChat = item.id === "chat";
  const hasChildren = isChat || (!!item.children && item.children.length > 0);

  // Shared handlers for pointer + keyboard. Focus-within on the <li> opens
  // the submenu so keyboard users can Tab into children.
  const handlePointerEnter = () => {
    if (hasChildren) onOpen();
  };
  const handlePointerLeave = () => {
    if (hasChildren) onClose();
  };
  const handleFocus = () => {
    if (hasChildren) onOpen();
  };
  const handleBlur: React.FocusEventHandler<HTMLLIElement> = (e) => {
    if (!hasChildren) return;
    if (!e.currentTarget.contains(e.relatedTarget as Node | null)) {
      onClose();
    }
  };

  return (
    <li
      className="relative"
      onMouseEnter={handlePointerEnter}
      onMouseLeave={handlePointerLeave}
      onFocus={handleFocus}
      onBlur={handleBlur}
    >
      <Link
        href={item.href}
        aria-current={active ? "page" : undefined}
        aria-haspopup={hasChildren ? "menu" : undefined}
        aria-expanded={hasChildren ? expanded : undefined}
        className={cn(
          "relative z-10 inline-flex items-center gap-2 rounded-full px-3 py-1.5",
          "text-sm font-medium transition-colors",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          active
            ? "text-primary-foreground"
            : "text-muted-foreground hover:text-foreground"
        )}
      >
        {active ? (
          <motion.span
            layoutId="island-active"
            aria-hidden="true"
            className="absolute inset-0 -z-10 rounded-full bg-primary"
            transition={{ type: "spring", stiffness: 400, damping: 32 }}
          />
        ) : null}
        <Icon className="h-4 w-4" aria-hidden="true" />
        <span className="hidden sm:inline">{item.label}</span>
        <span className="sr-only sm:hidden">{item.label}</span>
      </Link>

      {hasChildren ? (
        <AnimatePresence>
          {expanded ? (
            <motion.div
              role="menu"
              aria-label={`${item.label} submenu`}
              initial={{ opacity: 0, y: -4, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -4, scale: 0.98 }}
              transition={{ duration: 0.15, ease: "easeOut" }}
              className={cn(
                "absolute left-1/2 top-full mt-2 -translate-x-1/2",
                "rounded-xl border border-border/60 bg-card/95 shadow-xl backdrop-blur-md",
                item.groupedSubmenu ? "p-0" : "w-72 p-1.5"
              )}
            >
              {isChat ? (
                <ChatSubmenu onClose={onClose} />
              ) : item.groupedSubmenu ? (
                <GroupedSubmenu navChildren={item.children!} onClose={onClose} />
              ) : (
                item.children!.map((child) => (
                  <Link
                    key={child.href}
                    href={child.href}
                    role="menuitem"
                    className={cn(
                      "flex flex-col gap-0.5 rounded-md px-3 py-2",
                      "text-sm transition-colors",
                      "hover:bg-muted focus-visible:bg-muted",
                      "focus-visible:outline-none"
                    )}
                  >
                    <span className="font-medium text-foreground">
                      {child.label}
                    </span>
                    {child.description ? (
                      <span className="text-xs text-muted-foreground">
                        {child.description}
                      </span>
                    ) : null}
                  </Link>
                ))
              )}
            </motion.div>
          ) : null}
        </AnimatePresence>
      ) : null}
    </li>
  );
}
