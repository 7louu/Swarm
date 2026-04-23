import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";

export default function WelcomePage() {
  return (
    <div className="space-y-6 text-center">
      <div className="space-y-2">
        <h1 className="text-3xl font-semibold tracking-tight">
          Welcome to Swarm
        </h1>
        <p className="text-muted-foreground">
          Let&apos;s set up your AI workspace in a few quick steps.
        </p>
      </div>
      <ul className="mx-auto max-w-sm space-y-2 text-left text-sm text-muted-foreground">
        <li>- Pick an avatar</li>
        <li>- Tell us what you plan to use Swarm for</li>
        <li>- Optionally connect integrations like LinkedIn</li>
      </ul>
      <Link href="/profile" className={buttonVariants({ size: "lg" })}>
        Get started
      </Link>
    </div>
  );
}
