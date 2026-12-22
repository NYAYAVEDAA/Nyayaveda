import axios from "axios";

function getCookie(name) {
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split("=")[1]) : "";
}

const api = axios.create({
  baseURL: "/api/v1",
  headers: { "X-Session-Mode": "cookie" },
  withCredentials: true,
});

api.interceptors.request.use((config) => {
  const method = (config.method || "get").toUpperCase();
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrf = getCookie("nyaya_csrf_token");
    if (csrf) {
      config.headers["X-CSRF-Token"] = csrf;
    }
  }
  return config;
});

let refreshing;

async function restoreSession() {
  if (!refreshing) {
    const before = getCookie("nyaya_csrf_token");
    const rotate = () =>
      before !== getCookie("nyaya_csrf_token")
        ? Promise.resolve()
        : axios.post(
            "/api/v1/auth/refresh",
            {},
            {
              withCredentials: true,
              headers: {
                "X-Session-Mode": "cookie",
                "X-CSRF-Token": getCookie("nyaya_csrf_token"),
              },
            },
          );
    // Coordinate simultaneous refreshes from tabs sharing the same cookies.
    refreshing = (
      globalThis.navigator?.locks?.request
        ? navigator.locks.request("nyaya-refresh", rotate)
        : rotate()
    ).finally(() => {
      refreshing = undefined;
    });
  }
  return refreshing;
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    if (
      error.response?.status === 401 &&
      original &&
      !original._retry &&
      !/^\/auth\/(login|register|refresh|forgot-password|reset-password)/.test(
        original.url,
      ) &&
      getCookie("nyaya_csrf_token")
    ) {
      original._retry = true;
      try {
        await restoreSession();
      } catch (failure) {
        if (
          [401, 403].includes(failure.response?.status) &&
          typeof window !== "undefined"
        )
          window.dispatchEvent(new Event("nyaya:expired"));
        throw failure;
      }
      return api(original);
    }
    const detail = error?.response?.data?.detail;
    if (Array.isArray(detail)) {
      const messages = detail
        .map((d) => {
          if (typeof d === "string") return d;
          const field = Array.isArray(d?.loc) ? d.loc[d.loc.length - 1] : "";
          const rawMsg = (d?.msg || "Invalid input.").replace(
            /^Value error,\s*/i,
            "",
          );
          return field && field !== "body" ? `${field}: ${rawMsg}` : rawMsg;
        })
        .filter(Boolean);
      error.response.data.detail = messages.join(" • ") || "Validation error.";
    } else if (detail && typeof detail === "object") {
      error.response.data.detail = detail.message || JSON.stringify(detail);
    }
    return Promise.reject(error);
  },
);

export default api;
