import { create } from 'zustand';

export const useAIStore = create((set) => ({
  isOpen: false,
  activeTab: 'title',
  editorId: null,
  context: null,
  open: (tab = 'title', context = null) => set({ isOpen: true, activeTab: tab, context, editorId: context?.editorId || null }),
  close: () => set({ isOpen: false, context: null }),
  setTab: (activeTab) => set({ activeTab }),
  setContext: (context) => set({ context, editorId: context?.editorId || null }),
}));
