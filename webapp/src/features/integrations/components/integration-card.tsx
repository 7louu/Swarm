"use client";

import { useState } from "react";
import { CheckCircle2, ExternalLink, Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { cn } from "@/lib/utils";

import type { Integration } from "../api";
import {
  useDisconnectIntegrationMutation,
  useStartAtlassianAuthMutation,
  useStartGoogleCalendarAuthMutation,
  useStartHubspotAuthMutation,
  useStartLinkedinAuthMutation,
} from "../queries";
import { getProviderMeta } from "../lib/providers";

interface IntegrationCardProps {
  integration: Integration;
  /**
   * Where to return the user after OAuth. Defaults to the current pathname
   * so the user lands back on the page that initiated the connect.
   */
  returnTo?: string;
  /** Compact variant used in the onboarding step. */
  compact?: boolean;
}

export function IntegrationCard({
  integration,
  returnTo,
  compact = false,
}: IntegrationCardProps) {
  const meta = getProviderMeta(integration.id);
  const Icon = meta?.icon;

  const [notified, setNotified] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);

  const startAuth = useStartLinkedinAuthMutation();
  const startHubspotAuth = useStartHubspotAuthMutation();
  const startAtlassianAuth = useStartAtlassianAuthMutation();
  const startGoogleCalendarAuth = useStartGoogleCalendarAuthMutation();
  const disconnect = useDisconnectIntegrationMutation();

  const isLive = integration.status === "live";
  const isConnected = integration.connection.connected;
  const isLinkedin = integration.id === "linkedin";
  const isHubspot = integration.id === "hubspot";
  const isAtlassian = integration.id === "atlassian";
  const isGoogleCalendar = integration.id === "google_calendar";
  const supportsConnect = isLinkedin || isHubspot || isAtlassian || isGoogleCalendar;

  const handleConnect = async () => {
    if (!supportsConnect) return;
    const target =
      returnTo ??
      (typeof window !== "undefined"
        ? window.location.pathname + window.location.search
        : "/studio/integrations");
    let auth_url: string;
    if (isHubspot) {
      ({ auth_url } = await startHubspotAuth.mutateAsync(target));
    } else if (isAtlassian) {
      ({ auth_url } = await startAtlassianAuth.mutateAsync(target));
    } else if (isGoogleCalendar) {
      ({ auth_url } = await startGoogleCalendarAuth.mutateAsync(target));
    } else {
      ({ auth_url } = await startAuth.mutateAsync(target));
    }
    window.location.href = auth_url;
  };

  const handleDisconnect = async () => {
    await disconnect.mutateAsync(integration.id);
    setConfirmOpen(false);
  };

  const statusBadge = (() => {
    if (!isLive) {
      return <Badge variant="secondary">Coming soon</Badge>;
    }
    if (isConnected) {
      return (
        <Badge className="bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-transparent">
          <CheckCircle2 className="h-3 w-3" aria-hidden />
          Connected
        </Badge>
      );
    }
    return <Badge variant="outline">Not connected</Badge>;
  })();

  return (
    <>
      <Card
        className={cn(
          "group relative flex w-full flex-col gap-4 overflow-hidden p-5 transition-all duration-200",
          "hover:-translate-y-0.5 hover:border-border hover:shadow-[0px_8px_20px_rgba(26,26,30,0.06)]",
          !isLive && "opacity-90",
          compact && "gap-3 p-4",
        )}
      >
        {/* Accent spotlight */}
        {meta?.accentHex ? (
          <div
            aria-hidden
            className={cn(
              "pointer-events-none absolute -top-16 -right-16 h-36 w-36 rounded-full blur-3xl transition-opacity duration-300",
              "opacity-20 group-hover:opacity-40",
            )}
            style={{ backgroundColor: meta.accentHex }}
          />
        ) : null}

        <div className="relative flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div
              className={cn(
                "flex h-10 w-10 items-center justify-center rounded-lg border transition-transform duration-200 group-hover:scale-105",
                compact && "h-9 w-9",
              )}
              style={
                meta?.accentHex
                  ? {
                      backgroundColor: `${meta.accentHex}14`,
                      borderColor: `${meta.accentHex}33`,
                    }
                  : undefined
              }
              aria-hidden
            >
              {Icon ? (
                <Icon
                  className="h-5 w-5"
                  style={
                    meta?.accentHex ? { color: meta.accentHex } : undefined
                  }
                />
              ) : (
                <span className="text-sm font-semibold">
                  {integration.name.charAt(0)}
                </span>
              )}
            </div>
            <div className="flex flex-col">
              <span className="font-medium leading-none">
                {integration.name}
              </span>
              <span className="mt-1 text-xs capitalize text-muted-foreground">
                {integration.category.replace("_", " ")}
              </span>
            </div>
          </div>
          {statusBadge}
        </div>

        <p className="relative text-sm text-muted-foreground">
          {integration.description}
        </p>

        {isConnected && integration.connection.account_name && !compact ? (
          <p className="relative text-xs text-muted-foreground">
            Account:{" "}
            <span className="font-medium text-foreground">
              {integration.connection.account_name}
            </span>
          </p>
        ) : null}

        <div className="relative mt-auto flex items-center justify-between gap-2 pt-2">
          {integration.docs_url && !compact ? (
            <a
              href={integration.docs_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
            >
              Docs
              <ExternalLink className="h-3 w-3" aria-hidden />
            </a>
          ) : (
            <span />
          )}

          {!isLive ? (
            <Button
              size="sm"
              variant="outline"
              disabled={notified}
              onClick={() => setNotified(true)}
            >
              {notified ? "We'll let you know" : "Notify me"}
            </Button>
          ) : isConnected ? (
            <Button
              size="sm"
              variant="outline"
              onClick={() => setConfirmOpen(true)}
              disabled={disconnect.isPending}
            >
              Disconnect
            </Button>
          ) : (
            <Button
              size="sm"
              onClick={handleConnect}
              disabled={
                startAuth.isPending ||
                startHubspotAuth.isPending ||
                startAtlassianAuth.isPending
              }
            >
              {startAuth.isPending ||
              startHubspotAuth.isPending ||
              startAtlassianAuth.isPending ? (
                <>
                  <Loader2 className="h-3 w-3 animate-spin" aria-hidden />
                  Connecting
                </>
              ) : (
                "Connect"
              )}
            </Button>
          )}
        </div>
      </Card>

      <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Disconnect {integration.name}?</DialogTitle>
            <DialogDescription>
              Agents will no longer be able to publish on your behalf. You can
              reconnect at any time.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirmOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={handleDisconnect}
              disabled={disconnect.isPending}
            >
              {disconnect.isPending ? "Disconnecting..." : "Disconnect"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
