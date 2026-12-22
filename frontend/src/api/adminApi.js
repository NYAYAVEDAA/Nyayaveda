import api from "./client";

export const adminApi = {
  listUsers: (params) => api.get("/admin/users", { params }).then((r) => r.data),
  updateUserRoleStatus: (userId, payload) =>
    api.patch(`/admin/users/${userId}/role-status`, payload).then((r) => r.data),
  listLawyers: (params) => api.get("/admin/lawyers", { params }).then((r) => r.data),
  verifyLawyer: (lawyerId, payload) =>
    api.patch(`/admin/lawyers/${lawyerId}/verify`, payload).then((r) => r.data),
  downloadDocument: (lawyerId) =>
    api.get(`/admin/lawyers/${lawyerId}/document`, { responseType: "blob" }),
  listAuditLogs: (params) => api.get("/admin/audit-logs", { params }).then((r) => r.data),
  exportAuditLogsCsv: () =>
    api.get("/admin/audit-logs/export", { responseType: "blob" }),
  listAiRuns: (params) => api.get("/admin/ai-runs", { params }).then((r) => r.data),
  listOnboarding: () => api.get("/admin/onboarding").then((r) => r.data),
  decideOnboarding: (onboardingId, payload) =>
    api.patch(`/admin/onboarding/${onboardingId}/decide`, payload).then((r) => r.data),
};
