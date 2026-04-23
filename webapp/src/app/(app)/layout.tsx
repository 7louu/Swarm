import type { ReactNode } from "react";

// Minimal authenticated shell. Global navigation will be added in a later
// ticket; for now each leaf (chat, workspace, studio, settings) renders inside
// this pass-through. Middleware guarantees the user is authenticated before
// reaching any (app)/* route.
export default function AppLayout({ children }: { children: ReactNode }) {
  return <div className="flex min-h-full flex-1 flex-col">{children}</div>;
}