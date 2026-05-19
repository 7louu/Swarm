import { create } from "zustand";

interface ChatUIState {
  isSessionsDrawerOpen: boolean;
  setSessionsDrawerOpen: (v: boolean) => void;
  toggleSessionsDrawer: () => void;

  isCommandPaletteOpen: boolean;
  setCommandPaletteOpen: (v: boolean) => void;
  toggleCommandPalette: () => void;
}

export const useChatUIStore = create<ChatUIState>((set) => ({
  isSessionsDrawerOpen: false,
  setSessionsDrawerOpen: (v) => set({ isSessionsDrawerOpen: v }),
  toggleSessionsDrawer: () =>
    set((s) => ({ isSessionsDrawerOpen: !s.isSessionsDrawerOpen })),

  isCommandPaletteOpen: false,
  setCommandPaletteOpen: (v) => set({ isCommandPaletteOpen: v }),
  toggleCommandPalette: () =>
    set((s) => ({ isCommandPaletteOpen: !s.isCommandPaletteOpen })),
}));
