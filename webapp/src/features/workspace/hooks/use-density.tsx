"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

export type Density = "comfortable" | "compact";

const STORAGE_KEY = "workspace.density";

interface DensityContextValue {
  density: Density;
  setDensity: (d: Density) => void;
  toggle: () => void;
}

const DensityContext = createContext<DensityContextValue | null>(null);

export function DensityProvider({ children }: { children: ReactNode }) {
  // Mount with the default. Reading localStorage during render would cause a
  // hydration mismatch; instead we hydrate it from an effect after mount.
  const [density, setDensityState] = useState<Density>("comfortable");

  useEffect(() => {
    if (typeof window === "undefined") return;
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored === "compact" || stored === "comfortable") {
      // Hydrate from localStorage on mount only. Safe because the effect runs
      // once (empty deps) and the new value is always one of the two valid
      // literals, so no loop can occur.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setDensityState(stored);
    }
  }, []);

  const setDensity = useCallback((next: Density) => {
    setDensityState(next);
    if (typeof window !== "undefined") {
      window.localStorage.setItem(STORAGE_KEY, next);
    }
  }, []);

  const toggle = useCallback(() => {
    setDensityState((prev) => {
      const next: Density = prev === "compact" ? "comfortable" : "compact";
      if (typeof window !== "undefined") {
        window.localStorage.setItem(STORAGE_KEY, next);
      }
      return next;
    });
  }, []);

  const value = useMemo(
    () => ({ density, setDensity, toggle }),
    [density, setDensity, toggle]
  );

  return (
    <DensityContext.Provider value={value}>{children}</DensityContext.Provider>
  );
}

export function useDensity() {
  const ctx = useContext(DensityContext);
  if (!ctx) {
    throw new Error("useDensity must be used within a DensityProvider");
  }
  return ctx;
}
