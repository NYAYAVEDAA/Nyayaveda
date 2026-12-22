import api from "./client";

export const draftReportApi = {
  getTemplates: () => api.get("/drafts/templates").then((r) => r.data),
  generateDraft: (caseId, payload) =>
    api.post(`/drafts/cases/${caseId}/generate`, payload).then((r) => r.data),
  listDrafts: (caseId) => api.get(`/drafts/cases/${caseId}`).then((r) => r.data),
  getDraft: (draftId) => api.get(`/drafts/${draftId}`).then((r) => r.data),
  updateDraft: (draftId, payload) =>
    api.patch(`/drafts/${draftId}`, payload).then((r) => r.data),
  improveDraft: (draftId, payload) =>
    api.post(`/drafts/${draftId}/improve`, payload).then((r) => r.data),
  listDraftVersions: (draftId) =>
    api.get(`/drafts/${draftId}/versions`).then((r) => r.data),
  compareDraftVersions: (draftId, fromVersion, toVersion) =>
    api
      .get(`/drafts/${draftId}/compare`, {
        params: { from_version: fromVersion, to_version: toVersion },
      })
      .then((r) => r.data),
  restoreDraftVersion: (draftId, versionNumber) =>
    api.post(`/drafts/${draftId}/versions/${versionNumber}/restore`).then((r) => r.data),
  reviewDraft: (draftId, payload) =>
    api.post(`/drafts/${draftId}/review`, payload).then((r) => r.data),
  exportDraft: (draftId, format, versionNumber = null) =>
    api.get(`/drafts/${draftId}/export`, {
      params: versionNumber ? { format, version_number: versionNumber } : { format },
      responseType: "blob",
    }),

  // Phase 3C: Case Intelligence, 14-Point Quality, 10 Drafting Tools, Encrypted Autosave & Internal Report
  getCaseIntelligence: (caseId, documentType = "Petition") =>
    api
      .get(`/drafts/cases/${caseId}/intelligence`, {
        params: { document_type: documentType },
      })
      .then((r) => r.data),
  getDraftQuality: (draftId) =>
    api.get(`/drafts/${draftId}/quality`).then((r) => r.data),
  runDraftTool: (draftId, payload) =>
    api.post(`/drafts/${draftId}/tools`, payload).then((r) => r.data),
  getAutosave: (draftId) =>
    api.get(`/drafts/${draftId}/autosave`).then((r) => r.data),
  saveAutosave: (draftId, payload) =>
    api.put(`/drafts/${draftId}/autosave`, payload).then((r) => r.data),
  deleteAutosave: (draftId) =>
    api.delete(`/drafts/${draftId}/autosave`).then((r) => r.data),
  exportInternalReport: (draftId) =>
    api.get(`/drafts/${draftId}/export-report`, {
      responseType: "blob",
    }),

  generateReport: (caseId) =>
    api.post(`/reports/cases/${caseId}/generate`).then((r) => r.data),
  listReports: (caseId) => api.get(`/reports/cases/${caseId}`).then((r) => r.data),
  reviewReport: (reportId, payload) =>
    api.post(`/reports/${reportId}/review`, payload).then((r) => r.data),
  exportReport: (reportId, format) =>
    api.get(`/reports/${reportId}/export`, {
      params: { format },
      responseType: "blob",
    }),
};
