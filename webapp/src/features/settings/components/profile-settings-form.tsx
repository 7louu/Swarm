"use client";

import Image from "next/image";
import { useEffect, useMemo, useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiResponseError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { User } from "@/types";

const AVATAR_STYLES = [
  { id: "avataaars", label: "Avataaars" },
  { id: "bottts", label: "Bottts" },
  { id: "adventurer", label: "Adventurer" },
  { id: "notionists", label: "Notionists" },
] as const;

function randomSeed() {
  return Math.random().toString(36).slice(2, 10);
}

function avatarUrl(style: string, seed: string) {
  const safeSeed = encodeURIComponent(seed || "swarm");
  return `https://api.dicebear.com/9.x/${style}/svg?seed=${safeSeed}`;
}

interface ProfileSettingsFormProps {
  initialUser: User | null;
}

export function ProfileSettingsForm({ initialUser }: ProfileSettingsFormProps) {
  const { user, refresh } = useAuth();

  const seed = initialUser ?? user;
  // Use a stable default so SSR and client render the same initial markup.
  // If the user has no saved seed, they can click Shuffle to randomize.
  const [displayName, setDisplayName] = useState(seed?.display_name ?? "");
  const [avatarSeed, setAvatarSeed] = useState(seed?.avatar_seed || "swarm");
  const [avatarStyle, setAvatarStyle] = useState<string>(
    seed?.avatar_style || AVATAR_STYLES[0].id
  );
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [syncedUserId, setSyncedUserId] = useState<string | null>(
    seed?.id ?? null
  );
  if (user && user.id !== syncedUserId) {
    setSyncedUserId(user.id);
    setDisplayName(user.display_name ?? "");
    if (user.avatar_seed) setAvatarSeed(user.avatar_seed);
    if (user.avatar_style) setAvatarStyle(user.avatar_style);
  }

  // SSR-fail recovery: if the server-side /me call failed, fetch the user
  // on the client so saved name, avatar, and email render correctly.
  useEffect(() => {
    if (!user) void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const previewUrl = useMemo(
    () => avatarUrl(avatarStyle, avatarSeed),
    [avatarStyle, avatarSeed]
  );

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setIsSubmitting(true);
    try {
      await api.patch<User>("/api/auth/me", {
        display_name: displayName || undefined,
        avatar_seed: avatarSeed,
        avatar_style: avatarStyle,
      });
      await refresh();
      setSuccess("Profile updated.");
    } catch (err) {
      if (err instanceof ApiResponseError) {
        setError(err.data.detail);
      } else {
        setError("Could not save your profile. Please try again.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      {error ? (
        <div
          role="alert"
          className="rounded-md bg-destructive/10 p-3 text-sm text-destructive"
        >
          {error}
        </div>
      ) : null}
      {success ? (
        <div
          role="status"
          className="rounded-md bg-emerald-500/10 p-3 text-sm text-emerald-600 dark:text-emerald-400"
        >
          {success}
        </div>
      ) : null}

      <section className="space-y-4 rounded-xl border border-border bg-card p-5">
        <div>
          <h2 className="text-sm font-semibold tracking-tight">Avatar</h2>
          <p className="text-xs text-muted-foreground">
            Your avatar is shown throughout the app.
          </p>
        </div>

        <div className="flex flex-col items-center gap-3 sm:flex-row sm:items-start">
          <div className="relative h-20 w-20 shrink-0 overflow-hidden rounded-full border border-border bg-muted">
            <Image
              src={previewUrl}
              alt="Avatar preview"
              fill
              sizes="80px"
              unoptimized
            />
          </div>
          <div className="flex-1 space-y-3">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {AVATAR_STYLES.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => setAvatarStyle(s.id)}
                  disabled={isSubmitting}
                  className={cn(
                    "flex flex-col items-center gap-1 rounded-md border p-2 text-xs transition",
                    avatarStyle === s.id
                      ? "border-primary bg-primary/5"
                      : "border-border hover:bg-muted"
                  )}
                  aria-pressed={avatarStyle === s.id}
                >
                  <span className="relative h-10 w-10 overflow-hidden rounded-full bg-muted">
                    <Image
                      src={avatarUrl(s.id, avatarSeed)}
                      alt={`${s.label} style`}
                      fill
                      sizes="40px"
                      unoptimized
                    />
                  </span>
                  <span>{s.label}</span>
                </button>
              ))}
            </div>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setAvatarSeed(randomSeed())}
              disabled={isSubmitting}
            >
              Shuffle seed
            </Button>
          </div>
        </div>
      </section>

      <section className="space-y-4 rounded-xl border border-border bg-card p-5">
        <div>
          <h2 className="text-sm font-semibold tracking-tight">Identity</h2>
          <p className="text-xs text-muted-foreground">
            How your name appears to your team.
          </p>
        </div>

        <div className="space-y-2">
          <label htmlFor="display_name" className="text-sm font-medium">
            Display name
          </label>
          <Input
            id="display_name"
            type="text"
            placeholder="Your name"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            autoComplete="name"
            maxLength={120}
            disabled={isSubmitting}
          />
        </div>

        <div className="space-y-2">
          <label className="text-sm font-medium">Email</label>
          <Input
            type="email"
            value={initialUser?.email ?? user?.email ?? ""}
            readOnly
            disabled
            className="cursor-not-allowed opacity-70"
          />
          <p className="text-xs text-muted-foreground">
            Email cannot be changed from settings.
          </p>
        </div>
      </section>

      <div className="flex justify-end">
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Saving..." : "Save changes"}
        </Button>
      </div>
    </form>
  );
}
