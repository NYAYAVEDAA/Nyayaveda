import api from "./client";

export const firmApi = {
  createFirm: (payload) => api.post("/firms", payload).then((r) => r.data),
  getMyFirms: () => api.get("/firms/my").then((r) => r.data),
  updateFirm: (firmId, payload) => api.patch(`/firms/${firmId}`, payload).then((r) => r.data),
  addMember: (firmId, payload) =>
    api.post(`/firms/${firmId}/members`, payload).then((r) => r.data),
  updateMember: (firmId, teamId, payload) =>
    api.patch(`/firms/${firmId}/members/${teamId}`, payload).then((r) => r.data),
  removeMember: (firmId, teamId) =>
    api.delete(`/firms/${firmId}/members/${teamId}`).then((r) => r.data),
  revokeInvitation: (firmId, invitationId) =>
    api.delete(`/firms/${firmId}/invitations/${invitationId}`).then((r) => r.data),
};
