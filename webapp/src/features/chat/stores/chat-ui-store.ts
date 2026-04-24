import { create } from "zustand";

// Ephemeral chat UI state only. The active session id lives in the URL
// (see /chat/[sessionId]) — do not duplicate it here.
//
// The old pinned sidebar has been replaced by two overlays:
//   * Sessions edge rail / drawer (floating, no layout shift)
//   * Command palette (cmdk, global Cmd+K / Ctrl+K)
interface ChatUIState {
  /** True while the sessions overlay drawer is open. */
  isSessionsDrawerOpen: boolean;
  setSessionsDrawerOpen: (v: boolean) => void;
  toggleSessionsDrawer: () => void;

  /** True while the global command palette is open. */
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
