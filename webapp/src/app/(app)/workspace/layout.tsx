import type { ReactNode } from "react";

import { WorkspaceNav } from "@/features/workspace/components/workspace-nav";

export default function WorkspaceLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex h-full w-full flex-col">
      <WorkspaceNav />
      <div className="flex-1 overflow-auto">{children}</div>
    </div>
  );
}
