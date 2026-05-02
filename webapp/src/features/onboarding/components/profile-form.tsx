"use client";

import Image from "next/image";
import { useEffect, useMemo, useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { useRouter } from "next/navigation";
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

interface ProfileFormProps {
  initialUser: User | null;
}

export function ProfileForm({ initialUser }: ProfileFormProps) {
  const router = useRouter();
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

  // SSR-fail recovery: if the root-layout /me call failed, trigger a client
  // refresh so the user's saved avatar/name appears when navigating back.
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
    setIsSubmitting(true);
    try {
      await api.patch<User>("/api/auth/me", {
        display_name: displayName || undefined,
        avatar_seed: avatarSeed,
        avatar_style: avatarStyle,
      });
      await refresh();
      router.push("/use-case");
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

  const reducedMotion = useReducedMotion();

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <motion.div
        className="space-y-2 text-center"
        initial={reducedMotion ? false : { opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35 }}
      >
        <h1 className="text-2xl font-semibold tracking-tight">Your profile</h1>
        <p className="text-sm text-muted-foreground">
          Pick a name and an avatar your team will see.
        </p>
      </motion.div>

      {error ? (
        <div
          role="alert"
          className="rounded-md bg-destructive/10 p-3 text-sm text-destructive"
        >
          {error}
        </div>
      ) : null}

      <div className="flex flex-col items-center gap-3">
        <div className="relative h-24 w-24 overflow-hidden rounded-full border border-border bg-muted">
          <Image
            src={previewUrl}
            alt="Avatar preview"
            fill
            sizes="96px"
            unoptimized
          />
        </div>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => setAvatarSeed(randomSeed())}
          disabled={isSubmitting}
        >
          Shuffle
        </Button>
      </div>

      <div className="space-y-2">
        <label className="text-sm font-medium">Style</label>
        <div className="grid grid-cols-4 gap-2">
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

      <Button type="submit" className="w-full" disabled={isSubmitting}>
        {isSubmitting ? "Saving..." : "Continue"}
      </Button>
    </form>
  );
}
