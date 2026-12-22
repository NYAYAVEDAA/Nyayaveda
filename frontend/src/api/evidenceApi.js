import api from "./client";

export const evidenceApi = {
  create: (caseId, payload) =>
    api.post(`/evidence/case/${caseId}`, payload).then((r) => r.data),
  listForCase: (caseId) =>
    api.get(`/evidence/case/${caseId}`).then((r) => r.data),
  update: (evidenceId, payload) =>
    api.patch(`/evidence/${evidenceId}`, payload).then((r) => r.data),
};
