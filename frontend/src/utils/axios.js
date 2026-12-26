import axios from "axios";
import {
  clearAuthSession,
  getRefreshToken,
  isAccessTokenExpired,
  isNetworkError,
  setAuthUser,
} from "./auth";
import { useAuthStore } from "../store/auth";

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

export const API_BASE = resolveApiBase();

const apiInstance = axios.create({
  baseURL: `${API_BASE}/api/v1/`,
  timeout: 50000,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

let refreshPromise = null;

const AUTH_ENDPOINTS = [
  "user/token/",
  "user/logout/",
  "user/register/",
  "user/password-reset/",
  "user/password-change/",
];

const isAuthRequest = (config) => {
  const url = config?.url || "";
  return AUTH_ENDPOINTS.some((endpoint) => url.includes(endpoint));
};

const PUBLIC_ENDPOINTS = [
  "post/lists/",
  "post/category/list/",
  "post/category/posts/",
  "post/details/",
  "feedback/",
];

const isPublicRequest = (config) => {
  const url = config?.url || "";
  return PUBLIC_ENDPOINTS.some((endpoint) => url.startsWith(endpoint));
};

const refreshAccessToken = async () => {
  if (!refreshPromise) {
    refreshPromise = getRefreshToken().finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
};

apiInstance.interceptors.request.use(
  (config) => {
    const accessToken = useAuthStore.getState().accessToken;

    // Auth flows use anonymous requests and must not be blocked by a stale
    // bearer token from another session.
    if (isAuthRequest(config)) {
      if (config.headers?.Authorization) {
        delete config.headers.Authorization;
      }
      return config;
    }

    // Public endpoints receive the bearer token only when it is valid so
    // user-specific fields (likes/bookmarks) still populate, but a public
    // request never triggers a token refresh.
    if (accessToken && !isAccessTokenExpired(accessToken)) {
      config.headers.Authorization = `Bearer ${accessToken}`;
    } else if (config.headers?.Authorization) {
      delete config.headers.Authorization;
    }

    return config;
  },
  (error) => Promise.reject(error)
);

apiInstance.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    if (!originalRequest || isAuthRequest(originalRequest)) {
      return Promise.reject(error);
    }

    if (isPublicRequest(originalRequest)) {
      return Promise.reject(error);
    }

    if (error.response?.status !== 401 || originalRequest._retry) {
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      const response = await refreshAccessToken();
      if (!response?.access) {
        throw new Error("No access token returned");
      }
      setAuthUser(response.access);
      originalRequest.headers = originalRequest.headers || {};
      originalRequest.headers.Authorization = `Bearer ${response.access}`;
      return apiInstance(originalRequest);
    } catch (refreshError) {
      const status = refreshError?.response?.status;
      const invalidSession = status === 400 || status === 401 || status === 403;

      if (invalidSession) {
        clearAuthSession();
      } else if (isNetworkError(refreshError) || !status || status >= 500) {
        // Temporary outage: keep session hint for next restore; clear only in-memory token.
        clearAuthSession({ keepSessionHint: true });
      } else {
        clearAuthSession();
      }

      if (originalRequest.headers) {
        delete originalRequest.headers.Authorization;
      }
      return Promise.reject(refreshError);
    }
  }
);

export default apiInstance;
