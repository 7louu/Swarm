import type { ReactNode } from "react";

import { WorkspaceRail } from "@/features/workspace/components/workspace-rail";
import { DetailDrawer } from "@/features/workspace/components/detail-drawer";
import { DensityProvider } from "@/features/workspace/hooks/use-density";

export default function WorkspaceLayout({ children }: { children: ReactNode }) {
  return (
    <DensityProvider>
      <div className="flex h-full w-full flex-col pt-20 md:flex-row md:pt-24">
        <WorkspaceRail />
        <main className="flex min-w-0 flex-1 flex-col overflow-y-auto">
          {children}
        </main>
        <DetailDrawer />
      </div>
    </DensityProvider>
  );
}

