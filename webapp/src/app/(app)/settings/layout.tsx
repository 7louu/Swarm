import type { ReactNode } from "react";
import { SettingsNav } from "@/features/settings/components/settings-nav";

export default function SettingsLayout({ children }: { children: ReactNode }) {
  return (
    <div className="mx-auto w-full max-w-3xl space-y-6 p-6 pt-24 md:p-10 md:pt-28">
      <header className="space-y-1">
        <h1 className="font-heading text-2xl font-semibold tracking-tight">
          Settings
        </h1>
        <p className="text-sm text-muted-foreground">
          Manage your profile, preferences, and account security.
        </p>
      </header>
      <SettingsNav />
      <div>{children}</div>
    </div>
  );
}
