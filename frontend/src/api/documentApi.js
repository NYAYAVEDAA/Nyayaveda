import api from "./client";

export const documentApi = {
  upload: (caseId, { file, docType, languageOverride, manualText }) => {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("doc_type", docType || "Other");
    if (languageOverride) formData.append("language_override", languageOverride);
    if (manualText) formData.append("manual_text", manualText);
    return api
      .post(`/documents/case/${caseId}/upload`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  listForCase: (caseId) => api.get(`/documents/case/${caseId}`).then((r) => r.data),
  download: (documentId) =>
    api.get(`/documents/${documentId}/download`, { responseType: "blob" }),
  updateText: (documentId, payload) =>
    api.patch(`/documents/${documentId}/text`, payload).then((r) => r.data),
  getPermissions: (documentId) =>
    api.get(`/documents/${documentId}/permissions`).then((r) => r.data),
  setPermission: (documentId, payload) =>
    api.put(`/documents/${documentId}/permissions`, payload).then((r) => r.data),
  getOcrCapabilities: () =>
    api.get("/documents/ocr/capabilities").then((r) => r.data),
  getOcrReview: (documentId) =>
    api.get(`/documents/${documentId}/ocr-review`).then((r) => r.data),
  submitOcrReview: (documentId, payload) =>
    api.post(`/documents/${documentId}/ocr-review`, payload).then((r) => r.data),
  getPreviewPageBlob: (documentId, page = 1, rotate = 0) =>
    api.get(`/documents/${documentId}/preview-page`, {
      params: { page, rotate },
      responseType: "blob",
    }),
};
