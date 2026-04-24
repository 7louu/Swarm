"use client";

import { IntegrationsCatalog } from "@/features/integrations/components/integrations-catalog";

export default function IntegrationsStudioPage() {
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-5 py-8 md:px-8">
      <header className="flex flex-col gap-1">
        <h1 className="font-heading text-2xl font-semibold tracking-tight md:text-3xl">
          Integrations
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          Connect the tools your agents need. LinkedIn is live today; more are
          on the way.
        </p>
      </header>
      <IntegrationsCatalog />
    </div>
  );
}
