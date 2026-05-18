"use client";

import { Bell, Calendar, Check, FileText, Share2, Zap } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";
import {
  useMarkAllNotificationsReadMutation,
  useMarkNotificationReadMutation,
  useNotificationsQuery,
} from "@/features/notifications/queries";
import type { NotificationItem } from "@/features/notifications/api";

function unreadCount(items: NotificationItem[] | undefined) {
  if (!items) return 0;
  return items.filter((n) => n.read_at === null).length;
}

function formatRelative(value: string) {
  const ts = new Date(value).getTime();
  const diffMs = Date.now() - ts;
  const m = Math.round(diffMs / 60000);
  if (m < 1) return "just now";
  if (m < 60) return `${m}m ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h}h ago`;
  const d = Math.round(h / 24);
  return `${d}d ago`;
}

function notificationHref(notification: NotificationItem): string | null {
  if (notification.type === "draft_ready") {
    const draftId = notification.payload?.draft_id;
    if (typeof draftId === "string") return `/workspace/drafts/${draftId}`;
  }
  if (notification.type === "linkedin_published") {
    const draftId = notification.payload?.draft_id;
    if (typeof draftId === "string") return `/workspace/drafts/${draftId}`;
  }
  if (notification.type === "automation_fired") {
    return "/workspace/automation";
  }
  if (notification.type === "calendar_event_created") {
    const link = notification.payload?.html_link;
    if (typeof link === "string") return link;
  }
  return null;
}

function notificationTitle(notification: NotificationItem): string {
  if (notification.type === "draft_ready") {
    const title = notification.payload?.title;
    return typeof title === "string" ? `Draft ready: ${title}` : "Draft ready for review";
  }
  if (notification.type === "automation_fired") {
    const label = notification.payload?.label;
    const count = notification.payload?.count;
    const suffix = typeof count === "number" && count > 1 ? ` (${count} drafts queued)` : "";
    return typeof label === "string" ? `Automation fired: ${label}${suffix}` : "Automation fired";
  }
  if (notification.type === "linkedin_published") {
    const preview = notification.payload?.content_preview;
    return typeof preview === "string" ? `Published on LinkedIn: ${preview}` : "Published on LinkedIn";
  }
  if (notification.type === "calendar_event_created") {
    const summary = notification.payload?.summary;
    const start = notification.payload?.start;
    const dateStr =
      typeof start === "string"
        ? new Date(start).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })
        : null;
    const base = typeof summary === "string" ? summary : "Calendar event created";
    return dateStr ? `${base} — ${dateStr}` : base;
  }
  return notification.type;
}

function notificationIcon(notification: NotificationItem) {
  if (notification.type === "automation_fired") return Zap;
  if (notification.type === "linkedin_published") return Share2;
  if (notification.type === "calendar_event_created") return Calendar;
  return FileText;
}

export function NotificationBell() {
  const [open, setOpen] = useState(false);
  const { data } = useNotificationsQuery({ refetchInterval: 30_000 });
  const markRead = useMarkNotificationReadMutation();
  const markAllRead = useMarkAllNotificationsReadMutation();

  const unread = useMemo(() => unreadCount(data?.items), [data]);

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger
        aria-label={unread > 0 ? `Notifications, ${unread} unread` : "Notifications"}
        className={cn(
          "relative inline-flex h-8 w-8 items-center justify-center rounded-full",
          "text-muted-foreground transition-colors hover:bg-muted hover:text-foreground",
        )}
      >
        <Bell className="h-4 w-4" aria-hidden="true" />
        {unread > 0 ? (
          <span
            aria-hidden="true"
            className="absolute -right-0.5 -top-0.5 inline-flex min-w-[16px] items-center justify-center rounded-full bg-primary px-1 text-[10px] font-semibold leading-none text-primary-foreground"
          >
            {unread > 99 ? "99+" : unread}
          </span>
        ) : null}
      </SheetTrigger>
      <SheetContent side="right" className="flex w-full flex-col p-0 sm:max-w-sm">
        <SheetHeader className="flex flex-row items-center justify-between border-b px-4 py-3 pr-12">
          <SheetTitle>Notifications</SheetTitle>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => markAllRead.mutate()}
            disabled={markAllRead.isPending || unread === 0}
          >
            <Check className="mr-1 h-3.5 w-3.5" /> Mark all read
          </Button>
        </SheetHeader>
        <div className="flex-1 overflow-y-auto">
          {!data || data.items.length === 0 ? (
            <div className="px-6 py-12 text-center text-sm text-muted-foreground">
              No notifications yet.
            </div>
          ) : (
            <ul className="divide-y divide-border/60">
              {data.items.map((notification) => {
                const href = notificationHref(notification);
                const isUnread = notification.read_at === null;
                const Icon = notificationIcon(notification);
                const inner = (
                  <div
                    className={cn(
                      "flex items-start gap-3 px-4 py-3 transition-colors",
                      isUnread ? "bg-primary/5" : "bg-transparent",
                      "hover:bg-muted/40",
                    )}
                  >
                    <div className="mt-0.5 rounded-md bg-primary/10 p-1.5 text-primary">
                      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium">
                        {notificationTitle(notification)}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {formatRelative(notification.created_at)}
                      </p>
                    </div>
                    {isUnread ? (
                      <span
                        aria-hidden="true"
                        className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-primary"
                      />
                    ) : null}
                  </div>
                );
                if (href) {
                  return (
                    <li key={notification.id}>
                      <Link
                        href={href}
                        onClick={() => {
                          if (isUnread) markRead.mutate(notification.id);
                          setOpen(false);
                        }}
                      >
                        {inner}
                      </Link>
                    </li>
                  );
                }
                return (
                  <li key={notification.id}>
                    <button
                      type="button"
                      className="block w-full text-left"
                      onClick={() => {
                        if (isUnread) markRead.mutate(notification.id);
                      }}
                    >
                      {inner}
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </SheetContent>
    </Sheet>
  );
}
