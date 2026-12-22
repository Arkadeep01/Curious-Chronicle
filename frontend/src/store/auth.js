import { create } from "zustand";

const useAuthStore = create((set, get) => ({
  user: null,
  accessToken: null,
  isAuthReady: false,

  setAuth: (accessToken, user) => set({ accessToken, user }),
  setUser: (user) => set({ user }),
  setAccessToken: (accessToken) => set({ accessToken }),
  setAuthReady: (isAuthReady) => set({ isAuthReady }),

  logout: () => set({
    user: null,
    accessToken: null,
  }),

  isLoggedIn: () => !!get().accessToken,
}));

export { useAuthStore };
