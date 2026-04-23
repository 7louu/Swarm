"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";

interface AuthProviders {
  google_enabled: boolean;
  email_verification_required: boolean;
}

export function useAuthProviders(): AuthProviders | null {
  const [providers, setProviders] = useState<AuthProviders | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .get<AuthProviders>("/api/auth/providers")
      .then((data) => {
        if (!cancelled) setProviders(data);
      })
      .catch(() => {
        if (!cancelled) {
          setProviders({
            google_enabled: false,
            email_verification_required: false,
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return providers;
}
