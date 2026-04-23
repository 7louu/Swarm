import { create } from "zustand";

// Ephemeral chat UI state only. The active session id lives in the URL
// (see /chat/[sessionId]) — do not duplicate it here.
interface ChatUIState {
  /** Collapsed on md+; drawer on mobile. */
  isSidebarCollapsed: boolean;
  toggleSidebar: () => void;
  setSidebarCollapsed: (v: boolean) => void;

  /** Mobile drawer visibility (separate from md+ collapse). */
  isMobileSidebarOpen: boolean;
  setMobileSidebarOpen: (v: boolean) => void;
}

export const useChatUIStore = create<ChatUIState>((set) => ({
  isSidebarCollapsed: false,
  toggleSidebar: () =>
    set((s) => ({ isSidebarCollapsed: !s.isSidebarCollapsed })),
  setSidebarCollapsed: (v) => set({ isSidebarCollapsed: v }),

  isMobileSidebarOpen: false,
  setMobileSidebarOpen: (v) => set({ isMobileSidebarOpen: v }),
}));
