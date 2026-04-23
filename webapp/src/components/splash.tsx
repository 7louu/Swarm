export function Splash() {
  return (
    <div className="flex min-h-screen w-full items-center justify-center bg-background">
      <div className="flex flex-col items-center gap-4">
        <div
          className="h-16 w-16 rounded-2xl bg-gradient-to-br from-primary to-primary/60
                     shadow-lg shadow-primary/30 animate-[pulse_1.6s_ease-in-out_infinite]"
          aria-hidden="true"
        />
        <span className="font-heading text-2xl font-semibold tracking-tight">
          Swarm
        </span>
        <span className="text-xs text-muted-foreground">
          Loading your workspace...
        </span>
      </div>
    </div>
  );
}
