import { create } from "zustand";
import type { User, Strategy, Alert, PortfolioSummary } from "@/types";

interface AuthStore {
  user: User | null;
  isAuthenticated: boolean;
  setUser: (user: User | null) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthStore>((set) => ({
  user: null,
  isAuthenticated: false,
  setUser: (user) => set({ user, isAuthenticated: !!user }),
  logout: () => {
    if (typeof window !== "undefined") {
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");
    }
    set({ user: null, isAuthenticated: false });
  },
}));

interface StrategyStore {
  strategies: Strategy[];
  setStrategies: (strategies: Strategy[]) => void;
  updateStrategy: (id: number, data: Partial<Strategy>) => void;
}

export const useStrategyStore = create<StrategyStore>((set) => ({
  strategies: [],
  setStrategies: (strategies) => set({ strategies }),
  updateStrategy: (id, data) =>
    set((state) => ({
      strategies: state.strategies.map((s) =>
        s.id === id ? { ...s, ...data } : s
      ),
    })),
}));

interface AlertStore {
  alerts: Alert[];
  unreadCount: number;
  setAlerts: (alerts: Alert[]) => void;
}

export const useAlertStore = create<AlertStore>((set) => ({
  alerts: [],
  unreadCount: 0,
  setAlerts: (alerts) =>
    set({
      alerts,
      unreadCount: alerts.filter((a) => !a.is_read).length,
    }),
}));

interface PortfolioStore {
  summary: PortfolioSummary | null;
  setSummary: (summary: PortfolioSummary) => void;
}

export const usePortfolioStore = create<PortfolioStore>((set) => ({
  summary: null,
  setSummary: (summary) => set({ summary }),
}));
