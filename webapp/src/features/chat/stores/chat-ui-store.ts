import { create } from "zustand";

interface ChatUIState {
  activeSessionId: string | null;
  setActiveSessionId: (id: string | null) => void;

  /** Collapsed on md+; drawer on mobile. */
  isSidebarCollapsed: boolean;
  toggleSidebar: () => void;
  setSidebarCollapsed: (v: boolean) => void;

  /** Mobile drawer visibility (separate from md+ collapse). */
  isMobileSidebarOpen: boolean;
  setMobileSidebarOpen: (v: boolean) => void;
}

export const useChatUIStore = create<ChatUIState>((set) => ({
  activeSessionId: null,
  setActiveSessionId: (id) => set({ activeSessionId: id }),

  isSidebarCollapsed: false,
  toggleSidebar: () =>
    set((s) => ({ isSidebarCollapsed: !s.isSidebarCollapsed })),
  setSidebarCollapsed: (v) => set({ isSidebarCollapsed: v }),

  isMobileSidebarOpen: false,
  setMobileSidebarOpen: (v) => set({ isMobileSidebarOpen: v }),
}));
