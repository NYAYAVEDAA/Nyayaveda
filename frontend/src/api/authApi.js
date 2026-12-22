import api from "./client";

export const authApi = {
  register: (payload) => api.post("/auth/register", payload).then((r) => r.data),
  login: (payload) => api.post("/auth/login", payload).then((r) => r.data),
  me: () => api.get("/auth/me").then((r) => r.data),
  updateMe: (payload) => api.patch("/auth/me", payload).then((r) => r.data),
  changePassword: (payload) => api.post("/auth/change-password", payload),
  forgotPassword: (payload) => api.post("/auth/forgot-password", payload).then((r) => r.data),
  resetPassword: (payload) => api.post("/auth/reset-password", payload).then((r) => r.data),
  logout: () => api.post("/auth/logout"),
  logoutAll: () => api.post("/auth/logout-all"),
  listSessions: () => api.get("/auth/sessions").then((r) => r.data),
  revokeSession: (sessionId) => api.post(`/auth/sessions/${sessionId}/revoke`).then((r) => r.data),
  deactivate: () => api.post("/auth/deactivate").then((r) => r.data),

  getPrivacyNotice: () => api.get("/compliance/privacy-notice").then((r) => r.data),
  listConsents: () => api.get("/compliance/consents").then((r) => r.data),
  recordConsent: (payload) => api.post("/compliance/consent", payload).then((r) => r.data),
  submitDsr: (payload) => api.post("/compliance/dsr", payload).then((r) => r.data),
  exportMyData: () => api.get("/compliance/my-data-export").then((r) => r.data),
};
