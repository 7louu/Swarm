import { cn } from "@/lib/utils";

interface AuthCardProps {
  title: string;
  description?: React.ReactNode;
  children: React.ReactNode;
  /** Renders below the form, full-width, separated by a thin divider. */
  footer?: React.ReactNode;
  className?: string;
}

/**
 * Glass surface card used by every auth page. Mirrors the chat composer's
 * dynamic-island aesthetic (rounded-3xl, bg-card/80, backdrop-blur, focus-
 * within gradient ring) so auth feels like the same product as chat.
 */
export function AuthCard({
  title,
  description,
  children,
  footer,
  className,
}: AuthCardProps) {
  return (
    <section
      aria-labelledby="auth-card-title"
      className={cn(
        "relative w-full max-w-md rounded-3xl border border-border/70 bg-card/80 p-6 shadow-sm backdrop-blur transition-shadow sm:p-8",
        "focus-within:border-primary/60 focus-within:shadow-md focus-within:ring-2 focus-within:ring-ring/20",
        // Subtle gradient ring on focus, ported from message-composer.tsx so
        // the auth card lights up while the user types.
        "before:pointer-events-none before:absolute before:inset-0 before:rounded-3xl before:bg-gradient-to-br before:from-primary/0 before:via-primary/0 before:to-primary/10 before:opacity-0 focus-within:before:opacity-100 before:transition-opacity",
        className,
      )}
    >
      <header className="relative mb-6 flex flex-col gap-1.5">
        <h1
          id="auth-card-title"
          className="font-heading text-2xl font-semibold tracking-tight"
        >
          {title}
        </h1>
        {description ? (
          <p className="text-sm text-muted-foreground">{description}</p>
        ) : null}
      </header>
      <div className="relative space-y-4">{children}</div>
      {footer ? (
        <footer className="relative mt-6 border-t border-border/60 pt-4 text-center text-sm text-muted-foreground">
          {footer}
        </footer>
      ) : null}
    </section>
  );
}
