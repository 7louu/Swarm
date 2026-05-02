"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import { buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

import { IntegrationCard } from "@/features/integrations/components/integration-card";
import { useIntegrationsQuery } from "@/features/integrations/queries";

const ONBOARDING_RETURN = "/integrations?onboarding=1";

export default function OnboardingIntegrationsPage() {
  const { data, isLoading, isError } = useIntegrationsQuery();

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35 }}
    >
      <div className="space-y-2 text-center">
        <h1 className="text-2xl font-semibold tracking-tight">
          Connect your tools
        </h1>
        <p className="text-sm text-muted-foreground">
          Optional. You can add integrations any time from Studio.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {isLoading ? (
          Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-28 rounded-xl" />
          ))
        ) : isError || !data ? (
          <div className="md:col-span-2 rounded-lg border border-destructive/50 bg-destructive/5 p-4 text-sm text-destructive">
            Could not load integrations.
          </div>
        ) : (
          data.integrations.map((integration) => (
            <IntegrationCard
              key={integration.id}
              integration={integration}
              returnTo={ONBOARDING_RETURN}
              compact
            />
          ))
        )}
      </div>

      <div className="flex justify-between">
        <Link href="/use-case" className={buttonVariants({ variant: "ghost" })}>
          Back
        </Link>
        <Link href="/done" className={buttonVariants()}>
          Continue
        </Link>
      </div>
    </motion.div>
  );
}
