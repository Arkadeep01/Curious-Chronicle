import axios from "axios";

const resolveApiBase = () => {
  const envBase = import.meta.env.VITE_API_URL;
  if (typeof envBase === "string" && envBase.trim()) {
    return envBase.replace(/\/$/, "");
  }
  if (typeof window !== "undefined" && window.location?.origin) {
    return window.location.origin.replace(/\/$/, "");
  }
  return "";
};

const API_BASE = resolveApiBase();

/**
 * Plain axios client for auth endpoints (login/register/refresh/logout) — no
 * auth interceptors, so a failed refresh cannot trigger an infinite loop.
 */
const authClient = axios.create({
  baseURL: `${API_BASE}/api/v1/`,
  timeout: 30000,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

export default authClient;
