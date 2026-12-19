"use client";

import { create } from "zustand";

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  is_verified: boolean;
  roles: string[];
}

interface AuthState {
  user: AuthUser | null;
  accessToken: string | null;
  darkMode: boolean;
  setAuth: (user: AuthUser, accessToken: string, refreshToken: string) => void;
  clearAuth: () => void;
  hydrate: () => void;
  toggleDarkMode: () => void;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  accessToken: null,
  darkMode: false,

  setAuth: (user, accessToken, refreshToken) => {
    if (typeof window !== "undefined") {
      localStorage.setItem("apptesthub_access_token", accessToken);
      localStorage.setItem("apptesthub_refresh_token", refreshToken);
      localStorage.setItem("apptesthub_user", JSON.stringify(user));
    }
    set({ user, accessToken });
  },

  clearAuth: () => {
    if (typeof window !== "undefined") {
      localStorage.removeItem("apptesthub_access_token");
      localStorage.removeItem("apptesthub_refresh_token");
      localStorage.removeItem("apptesthub_user");
    }
    set({ user: null, accessToken: null });
  },

  hydrate: () => {
    if (typeof window === "undefined") return;
    const token = localStorage.getItem("apptesthub_access_token");
    const rawUser = localStorage.getItem("apptesthub_user");
    const theme = localStorage.getItem("apptesthub_theme");
    const isDark = theme === "dark";
    if (isDark) document.documentElement.classList.add("dark");
    else document.documentElement.classList.remove("dark");

    let parsedUser: AuthUser | null = null;
    if (rawUser) {
      try {
        parsedUser = JSON.parse(rawUser);
      } catch {
        parsedUser = null;
      }
    }
    set({ user: parsedUser, accessToken: token, darkMode: isDark });
  },

  toggleDarkMode: () => {
    const next = !get().darkMode;
    if (typeof window !== "undefined") {
      localStorage.setItem("apptesthub_theme", next ? "dark" : "light");
      if (next) document.documentElement.classList.add("dark");
      else document.documentElement.classList.remove("dark");
    }
    set({ darkMode: next });
  },
}));
