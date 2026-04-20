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
import { api, setTokenGetter } from "@/lib/api";
import type { LoginResponse, User } from "@/types";

interface AuthContextValue {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function setAuthCookie(value: boolean) {
  if (value) {
    document.cookie = "is-authenticated=true; path=/; SameSite=Lax";
  } else {
    document.cookie =
      "is-authenticated=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT";
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => {
    if (typeof window !== "undefined") {
      return sessionStorage.getItem("swarm_token");
    }
    return null;
  });
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(() => {
    if (typeof window !== "undefined") {
      return sessionStorage.getItem("swarm_token") !== null;
    }
    return false;
  });

  useEffect(() => {
    setTokenGetter(() => token);
  }, [token]);

  useEffect(() => {
    if (!token) {
      return;
    }

    let cancelled = false;

    api
      .get<User>("/api/auth/me")
      .then((userData) => {
        if (!cancelled) {
          setUser(userData);
          setAuthCookie(true);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setToken(null);
          sessionStorage.removeItem("swarm_token");
          setAuthCookie(false);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [token]);

  const login = useCallback(async (email: string, password: string) => {
    const data = await api.post<LoginResponse>("/api/auth/login", {
      email,
      password,
    });
    sessionStorage.setItem("swarm_token", data.access_token);
    setToken(data.access_token);
  }, []);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
    sessionStorage.removeItem("swarm_token");
    setAuthCookie(false);
    window.location.href = "/login";
  }, []);

  const value = useMemo(
    () => ({
      user,
      token,
      isAuthenticated: !!token && !!user,
      isLoading,
      login,
      logout,
    }),
    [user, token, isLoading, login, logout]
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
