import api from "./client";

export const caseApi = {
  create: (payload) => api.post("/cases", payload).then((r) => r.data),
  list: (params) => api.get("/cases", { params }).then((r) => r.data),
  get: (caseId) => api.get(`/cases/${caseId}`).then((r) => r.data),
  update: (caseId, payload) => api.patch(`/cases/${caseId}`, payload).then((r) => r.data),
  assignMember: (caseId, payload) =>
    api.post(`/cases/${caseId}/members`, payload).then((r) => r.data),
  updateMember: (caseId, memberId, payload) =>
    api.patch(`/cases/${caseId}/members/${memberId}`, payload).then((r) => r.data),
};
