import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api";

function getCookieValue(name) {
  if (typeof document === "undefined") return null;
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split("=")[1]) : null;
}

const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 10000,
});

// Request interceptor: attaches CSRF token for HttpOnly cookie-based mutating requests
api.interceptors.request.use(
  (config) => {
    const method = (config.method || "get").toLowerCase();
    if (["post", "put", "patch", "delete"].includes(method)) {
      const isRefresh = config.url?.includes("/auth/refresh");
      const csrfToken = getCookieValue(
        isRefresh ? "csrf_refresh_token" : "csrf_access_token"
      );
      if (csrfToken) {
        config.headers["X-CSRF-TOKEN"] = csrfToken;
      }
    }
    return config;
  },
  (error) => Promise.reject(error)
);

let refreshPromise = null;

function normalizeError(error) {
  const status = error.response?.status || null;
  const serverPayload = error.response?.data;
  const normalizedMessage =
    serverPayload?.message ||
    serverPayload?.error?.message ||
    error.message ||
    "Unable to complete request.";

  return {
    status,
    code: serverPayload?.code || serverPayload?.error?.code || "API_ERROR",
    message: normalizedMessage,
    errors: serverPayload?.errors || serverPayload?.error?.details || {},
    originalError: error,
  };
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config || {};
    const status = error.response?.status;
    const code = error.response?.data?.code;
    const isAuthEndpoint =
      originalRequest.url?.includes("/auth/login") ||
      originalRequest.url?.includes("/auth/refresh") ||
      originalRequest.url?.includes("/auth/register");

    if (
      status === 401 &&
      code === "TOKEN_EXPIRED" &&
      !originalRequest._retry &&
      !isAuthEndpoint
    ) {
      originalRequest._retry = true;
      if (!refreshPromise) {
        refreshPromise = api.post("/auth/refresh").finally(() => {
          refreshPromise = null;
        });
      }
      try {
        await refreshPromise;
        return api(originalRequest);
      } catch (refreshError) {
        window.dispatchEvent(new CustomEvent("auth:expired"));
        return Promise.reject(normalizeError(refreshError));
      }
    }

    if (
      status === 401 &&
      !isAuthEndpoint &&
      !originalRequest.url?.includes("/auth/me")
    ) {
      window.dispatchEvent(new CustomEvent("auth:expired"));
    }

    return Promise.reject(normalizeError(error));
  }
);

export async function checkApiHealth() {
  const response = await api.get("/health");
  return response.data;
}

export async function getApiVersion() {
  const response = await api.get("/version");
  return response.data;
}

export default api;
