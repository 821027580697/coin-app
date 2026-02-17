import axios from "axios";

const api = axios.create({
  baseURL: "/api",
  headers: { "Content-Type": "application/json" },
});

// Attach token to requests
api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("access_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// Handle 401 → refresh token
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      const refreshToken = localStorage.getItem("refresh_token");
      if (refreshToken) {
        try {
          const { data } = await axios.post("/api/auth/refresh", {
            refresh_token: refreshToken,
          });
          localStorage.setItem("access_token", data.access_token);
          localStorage.setItem("refresh_token", data.refresh_token);
          originalRequest.headers.Authorization = `Bearer ${data.access_token}`;
          return api(originalRequest);
        } catch {
          localStorage.removeItem("access_token");
          localStorage.removeItem("refresh_token");
          window.location.href = "/login";
        }
      }
    }
    return Promise.reject(error);
  }
);

export default api;

// ===== Auth =====
export const authApi = {
  register: (data: { email: string; username: string; password: string }) =>
    api.post("/auth/register", data),
  login: (data: { email: string; password: string; totp_code?: string }) =>
    api.post("/auth/login", data),
  getMe: () => api.get("/auth/me"),
  updateMe: (data: Record<string, unknown>) => api.put("/auth/me", data),
  setup2FA: () => api.post("/auth/2fa/setup"),
  enable2FA: (code: string) => api.post("/auth/2fa/enable", { totp_code: code }),
  disable2FA: (code: string) => api.post("/auth/2fa/disable", { totp_code: code }),
  createApiKey: (data: { access_key: string; secret_key: string; label?: string }) =>
    api.post("/auth/api-keys", data),
  listApiKeys: () => api.get("/auth/api-keys"),
  deleteApiKey: (id: number) => api.delete(`/auth/api-keys/${id}`),
};

// ===== Strategies =====
export const strategyApi = {
  list: () => api.get("/strategies/"),
  get: (id: number) => api.get(`/strategies/${id}`),
  create: (data: Record<string, unknown>) => api.post("/strategies/", data),
  update: (id: number, data: Record<string, unknown>) => api.put(`/strategies/${id}`, data),
  start: (id: number) => api.post(`/strategies/${id}/start`),
  stop: (id: number) => api.post(`/strategies/${id}/stop`),
  delete: (id: number) => api.delete(`/strategies/${id}`),
};

// ===== Orders =====
export const orderApi = {
  list: (params?: Record<string, unknown>) => api.get("/orders/", { params }),
  trades: (params?: Record<string, unknown>) => api.get("/orders/trades", { params }),
};

// ===== Portfolio =====
export const portfolioApi = {
  summary: () => api.get("/portfolio/summary"),
  snapshots: (limit?: number) => api.get("/portfolio/snapshots", { params: { limit } }),
};

// ===== Alerts =====
export const alertApi = {
  list: (params?: Record<string, unknown>) => api.get("/alerts/", { params }),
  create: (data: Record<string, unknown>) => api.post("/alerts/", data),
  update: (id: number, data: Record<string, unknown>) => api.put(`/alerts/${id}`, data),
  readAll: () => api.post("/alerts/read-all"),
  delete: (id: number) => api.delete(`/alerts/${id}`),
};

// ===== Market =====
export const marketApi = {
  tickers: (markets: string) => api.get("/market/tickers", { params: { markets } }),
  candles: (market: string, interval?: string, count?: number) =>
    api.get(`/market/candles/${market}`, { params: { interval, count } }),
  orderbook: (market: string) => api.get(`/market/orderbook/${market}`),
  markets: () => api.get("/market/markets"),
};
