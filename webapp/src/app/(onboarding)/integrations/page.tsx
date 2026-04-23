import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";

export default function OnboardingIntegrationsPage() {
  return (
    <div className="space-y-6">
      <div className="space-y-2 text-center">
        <h1 className="text-2xl font-semibold tracking-tight">
          Connect your tools
        </h1>
        <p className="text-sm text-muted-foreground">
          Optional. You can add integrations any time from Studio.
        </p>
      </div>

      <div className="rounded-md border border-border p-4">
        <div className="flex items-center justify-between gap-4">
          <div>
            <div className="font-medium">LinkedIn</div>
            <div className="text-sm text-muted-foreground">
              Let the marketing agent publish drafts to your LinkedIn.
            </div>
          </div>
          <Button type="button" variant="outline" disabled>
            Coming soon
          </Button>
        </div>
      </div>

      <div className="flex justify-between">
        <Link href="/use-case" className={buttonVariants({ variant: "ghost" })}>
          Back
        </Link>
        <Link href="/done" className={buttonVariants()}>
          Continue
        </Link>
      </div>
    </div>
  );
}
