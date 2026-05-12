import Link from "next/link";
import { cn } from "@/lib/utils";

interface AuthShellProps {
  /** Left-side decorative panel — hidden below `lg`. */
  aside: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}

/**
 * Split-screen layout for /login, /signup, /verify. Aside is hidden below
 * `lg`; the consumer page is responsible for rendering an <AgentRibbon /> as
 * the mobile fallback above its form card.
 */
export function AuthShell({ aside, children, className }: AuthShellProps) {
  return (
    <div
      className={cn(
        "relative grid min-h-screen bg-background lg:grid-cols-[1.05fr_1fr]",
        className,
      )}
    >
      {/* Full-page dot grid — absolute child so bg-background on the wrapper
          is never clobbered; dots paint on top of the background-color. */}
      <div
        aria-hidden="true"
        className="dot-grid-animated pointer-events-none absolute inset-0"
      />
      <div className="hidden lg:block">{aside}</div>

      <main className="relative flex min-h-screen flex-col">
        {/* Subtle blobs on the form side too, so mobile (where aside is
            hidden) still has visual life. */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 -z-10 overflow-hidden lg:hidden"
        >
          <div className="motion-safe:animate-pulse absolute -top-10 left-1/4 h-48 w-48 rounded-full bg-primary/10 blur-3xl" />
          <div className="motion-safe:animate-pulse absolute bottom-0 right-1/4 h-56 w-56 rounded-full bg-purple-500/10 blur-3xl [animation-delay:1.5s]" />
        </div>

        <header className="flex items-center justify-end px-6 py-5 lg:px-10">
          <Link
            href="/login"
            className="text-xs text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:underline"
          >
            Need help signing in?
          </Link>
        </header>

        <div className="flex flex-1 items-center justify-center px-4 pb-10 sm:px-6">
          <div className="flex w-full max-w-md flex-col items-stretch gap-6">
            {children}
          </div>
        </div>
      </main>
    </div>
  );
}

