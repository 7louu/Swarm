"use client";

import { PanelLeft, X } from "lucide-react";
import { useEffect } from "react";
import { useAuth } from "@/hooks/use-auth";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { ConversationSidebar } from "@/features/chat/components/conversation-sidebar";
import { useChatUIStore } from "@/features/chat/stores/chat-ui-store";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { isLoading } = useAuth();
  const isCollapsed = useChatUIStore((s) => s.isSidebarCollapsed);
  const toggleCollapsed = useChatUIStore((s) => s.toggleSidebar);
  const isMobileOpen = useChatUIStore((s) => s.isMobileSidebarOpen);
  const setMobileOpen = useChatUIStore((s) => s.setMobileSidebarOpen);

  // Close mobile drawer on Escape
  useEffect(() => {
    if (!isMobileOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isMobileOpen, setMobileOpen]);

  if (isLoading) {
    return (
      <div className="flex h-dvh items-center justify-center">
        <p className="text-muted-foreground">Loading...</p>
      </div>
    );
  }

  return (
    <div className="flex h-dvh w-full overflow-hidden bg-background">
      {/* Desktop sidebar */}
      <div className="hidden md:block">
        <ConversationSidebar
          collapsed={isCollapsed}
          onToggleCollapsed={toggleCollapsed}
        />
      </div>

      {/* Mobile drawer */}
      {isMobileOpen ? (
        <>
          <div
            role="presentation"
            aria-hidden="true"
            onClick={() => setMobileOpen(false)}
            className="fixed inset-0 z-40 bg-background/80 backdrop-blur-sm md:hidden"
          />
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Conversations"
            className={cn(
              "fixed inset-y-0 left-0 z-50 md:hidden",
              "animate-in slide-in-from-left duration-200"
            )}
          >
            <ConversationSidebar />
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              onClick={() => setMobileOpen(false)}
              aria-label="Close sidebar"
              className="absolute right-2 top-2"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>
        </>
      ) : null}

      {/* Main content */}
      <main className="flex min-w-0 flex-1 flex-col">
        {/* Mobile topbar */}
        <div className="flex items-center gap-2 border-b border-border px-3 py-2 md:hidden">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={() => setMobileOpen(true)}
            aria-label="Open conversations"
          >
            <PanelLeft className="h-4 w-4" aria-hidden="true" />
          </Button>
          <span className="font-heading text-sm font-semibold">Swarm</span>
        </div>
        <div className="min-h-0 flex-1">{children}</div>
      </main>
    </div>
  );
}
