"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import type { ReactNode } from "react";
import { api } from "@/lib/api";
import type { User } from "@/types";

interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  sessionExpired: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  dismissSessionExpired: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

interface AuthProviderProps {
  children: ReactNode;
  initialUser: User | null;
}

export function AuthProvider({ children, initialUser }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(initialUser);
  const [sessionExpired, setSessionExpired] = useState(false);

  const login = useCallback(async (email: string, password: string) => {
    await api.post<{ access_token: string; token_type: string }>(
      "/api/auth/login",
      { email, password }
    );
    // Backend sets httpOnly `swarm_session` cookie; fetch /me to hydrate state.
    const me = await api.get<User>("/api/auth/me");
    setUser(me);
    setSessionExpired(false);
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.post("/api/auth/logout");
    } catch {
      // Even if the server call fails, drop local state.
    }
    setUser(null);
    setSessionExpired(false);
    if (typeof window !== "undefined") {
      window.location.href = "/login";
    }
  }, []);

  const refresh = useCallback(async () => {
    try {
      const me = await api.get<User>("/api/auth/me");
      setUser(me);
    } catch {
      setUser(null);
    }
  }, []);

  const dismissSessionExpired = useCallback(() => {
    setSessionExpired(false);
  }, []);

  // Listen for the global `auth:expired` event dispatched from the API client
  // when the silent refresh flow ultimately fails. We do NOT navigate away —
  // the page (and any composer draft) stays put while the user is prompted to
  // sign in again.
  useEffect(() => {
    if (typeof window === "undefined") return;
    const onExpired = () => {
      setUser(null);
      setSessionExpired(true);
    };
    window.addEventListener("auth:expired", onExpired);
    return () => window.removeEventListener("auth:expired", onExpired);
  }, []);

  const value = useMemo(
    () => ({
      user,
      isAuthenticated: !!user,
      sessionExpired,
      login,
      logout,
      refresh,
      dismissSessionExpired,
    }),
    [user, sessionExpired, login, logout, refresh, dismissSessionExpired]
  );

  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
