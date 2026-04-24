"use client";

import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { Moon, Settings, Sun, User as UserIcon, LogOut } from "lucide-react";
import { useTheme } from "next-themes";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";
import { useAuth } from "@/hooks/use-auth";
import { cn } from "@/lib/utils";

// Stable no-op subscriber for useSyncExternalStore. Returns false on the
// server and true after hydration, without triggering a setState-in-effect
// lint violation.
function subscribeNoop() {
  return () => {};
}

/** Two-letter initials derived from a display name or email. */
function getInitials(nameOrEmail: string | null | undefined): string {
  if (!nameOrEmail) return "?";
  const atIdx = nameOrEmail.indexOf("@");
  const local = atIdx > -1 ? nameOrEmail.slice(0, atIdx) : nameOrEmail;
  const parts = local
    .trim()
    .split(/[\s._-]+/)
    .filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return local.slice(0, 2).toUpperCase();
}

// Role chip color — matches the precedence used by the proxy and nav-items.
function roleBadge(role: string | undefined) {
  switch (role) {
    case "super_admin":
      return { label: "Super", color: "#a855f7" };
    case "admin":
      return { label: "Admin", color: "#f59e0b" };
    default:
      return { label: "Member", color: "#10b981" };
  }
}

/**
 * Right-anchored user identity chip for the dynamic island.
 *
 * Replaces the small avatar previously buried in the chat sidebar footer.
 * A larger avatar plus the name is visible on md+, and a popover menu exposes
 * Profile / Preferences / Security / Theme toggle / Sign out.
 */
export function UserIslandChip() {
  const { user, logout } = useAuth();
  const { resolvedTheme, setTheme } = useTheme();
  const mounted = useSyncExternalStore(
    subscribeNoop,
    () => true,
    () => false
  );

  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const isDark = mounted ? resolvedTheme === "dark" : true;

  // Close on outside click.
  useEffect(() => {
    if (!open) return;
    const onDown = (e: PointerEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(e.target as Node)
      ) {
        setOpen(false);
      }
    };
    document.addEventListener("pointerdown", onDown);
    return () => document.removeEventListener("pointerdown", onDown);
  }, [open]);

  // Close on Escape.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const handleThemeToggle = useCallback(() => {
    setTheme(isDark ? "light" : "dark");
  }, [isDark, setTheme]);

  if (!user) return null;

  const initials = getInitials(user.display_name ?? user.email);
  const avatarUrl =
    user.avatar_seed && user.avatar_style
      ? `https://api.dicebear.com/9.x/${user.avatar_style}/svg?seed=${encodeURIComponent(user.avatar_seed)}`
      : null;
  const name = user.display_name ?? user.email;
  const badge = roleBadge(user.role);

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label="Account menu"
        onClick={() => setOpen((v) => !v)}
        className={cn(
          "flex items-center gap-2 rounded-full px-1.5 py-1",
          "text-sm font-medium transition-colors",
          "hover:bg-muted/60",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        )}
      >
        <span className="relative inline-flex h-8 w-8 shrink-0 items-center justify-center overflow-hidden rounded-full bg-primary/15 text-xs font-semibold text-primary ring-1 ring-border/60">
          {avatarUrl ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={avatarUrl}
              alt=""
              className="h-full w-full object-cover"
              draggable={false}
            />
          ) : (
            <span>{initials}</span>
          )}
          <span
            aria-hidden="true"
            className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full ring-2 ring-card"
            style={{ backgroundColor: badge.color }}
          />
        </span>
        <span className="hidden max-w-[9rem] truncate md:inline">{name}</span>
      </button>

      <AnimatePresence>
        {open ? (
          <motion.div
            key="user-menu"
            role="menu"
            aria-label="Account menu"
            initial={{ opacity: 0, y: -6, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -6, scale: 0.98 }}
            transition={{ duration: 0.15, ease: "easeOut" }}
            className={cn(
              "absolute right-0 top-full mt-2 w-64",
              "rounded-xl border border-border/60 bg-card/95 p-1.5 shadow-xl backdrop-blur-md"
            )}
          >
            <div className="flex items-center gap-3 border-b border-border/60 px-3 py-3">
              <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-full bg-primary/15 text-sm font-semibold text-primary">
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
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium leading-tight">
                  {user.display_name ?? user.email}
                </p>
                <p className="mt-0.5 truncate text-xs text-muted-foreground">
                  {user.email}
                </p>
                <span
                  className="mt-1.5 inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-white"
                  style={{ backgroundColor: badge.color }}
                >
                  {badge.label}
                </span>
              </div>
            </div>

            <div className="p-1">
              <Link
                href="/settings/profile"
                role="menuitem"
                onClick={() => setOpen(false)}
                className="flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors hover:bg-muted focus-visible:bg-muted focus-visible:outline-none"
              >
                <UserIcon
                  className="h-4 w-4 text-muted-foreground"
                  aria-hidden="true"
                />
                Profile
              </Link>
              <Link
                href="/settings/preferences"
                role="menuitem"
                onClick={() => setOpen(false)}
                className="flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors hover:bg-muted focus-visible:bg-muted focus-visible:outline-none"
              >
                <Settings
                  className="h-4 w-4 text-muted-foreground"
                  aria-hidden="true"
                />
                Preferences
              </Link>
              <button
                type="button"
                role="menuitem"
                onClick={handleThemeToggle}
                className="flex w-full items-center justify-between rounded-md px-3 py-2 text-sm transition-colors hover:bg-muted focus-visible:bg-muted focus-visible:outline-none"
              >
                <span className="flex items-center gap-2.5">
                  {mounted && isDark ? (
                    <Moon
                      className="h-4 w-4 text-muted-foreground"
                      aria-hidden="true"
                    />
                  ) : (
                    <Sun
                      className="h-4 w-4 text-muted-foreground"
                      aria-hidden="true"
                    />
                  )}
                  Theme
                </span>
                <span className="text-xs text-muted-foreground">
                  {mounted ? (isDark ? "Dark" : "Light") : ""}
                </span>
              </button>
            </div>

            <div className="border-t border-border/60 p-1">
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setOpen(false);
                  void logout();
                }}
                className="flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-sm text-destructive transition-colors hover:bg-destructive/10 focus-visible:bg-destructive/10 focus-visible:outline-none"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                Sign out
              </button>
            </div>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}
