import api from "./client";

export const consultationApi = {
  create: (payload) => api.post("/consultations", payload).then((r) => r.data),
  getMy: (params) => api.get("/consultations/my", { params }).then((r) => r.data),
  getDetail: (id) => api.get(`/consultations/${id}`).then((r) => r.data),
  getHistory: (id) => api.get(`/consultations/${id}/history`).then((r) => r.data),
  respond: (consultationId, payload) =>
    api.patch(`/consultations/${consultationId}/respond`, payload).then((r) => r.data),
  reschedule: (consultationId, payload) =>
    api.patch(`/consultations/${consultationId}/reschedule`, payload).then((r) => r.data),
  assign: (consultationId, payload) =>
    api.post(`/consultations/${consultationId}/assign`, payload).then((r) => r.data),
  cancel: (consultationId, reason = null) =>
    api
      .patch(`/consultations/${consultationId}/cancel`, reason ? { reason } : undefined)
      .then((r) => r.data),
  submitFeedback: (consultationId, payload) =>
    api.post(`/consultations/${consultationId}/feedback`, payload).then((r) => r.data),

  setAvailability: (payload) => api.post("/consultations/availability", payload).then((r) => r.data),
  addBlackout: (payload) => api.post("/consultations/availability/blackout", payload).then((r) => r.data),
  getAvailability: (lawyerId) => api.get(`/consultations/availability/${lawyerId}`).then((r) => r.data),
  getSlots: (lawyerId, targetDate) =>
    api.get(`/consultations/lawyers/${lawyerId}/slots`, { params: { target_date: targetDate } }).then((r) => r.data),

  listMessages: (id) => api.get(`/consultations/${id}/messages`).then((r) => r.data),
  sendMessage: (id, payload) => api.post(`/consultations/${id}/messages`, payload).then((r) => r.data),
  markMessagesRead: (id) => api.post(`/consultations/${id}/messages/read`).then((r) => r.data),

  listDocuments: (id) => api.get(`/consultations/${id}/documents`).then((r) => r.data),
  uploadDocument: (id, file) => {
    const fd = new FormData();
    fd.append("file", file);
    return api.post(`/consultations/${id}/documents/upload`, fd).then((r) => r.data);
  },
  downloadDocument: (consultDocId) =>
    api.get(`/consultations/documents/${consultDocId}/download`, { responseType: "blob" }),

  generateAiSummary: (id) => api.post(`/consultations/${id}/ai-summary`).then((r) => r.data),
};
