import api from "./client";

export const notesRagApi = {
  createNote: (caseId, payload) =>
    api.post(`/notes/case/${caseId}`, payload).then((r) => r.data),
  listNotes: (caseId) => api.get(`/notes/case/${caseId}`).then((r) => r.data),
  updateNote: (noteId, payload) =>
    api.patch(`/notes/${noteId}`, payload).then((r) => r.data),
  getNotePermissions: (noteId) =>
    api.get(`/notes/${noteId}/permissions`).then((r) => r.data),
  setNotePermission: (noteId, payload) =>
    api.put(`/notes/${noteId}/permissions`, payload).then((r) => r.data),
  queryRag: (caseId, query, topK = 5) =>
    api.post(`/rag/cases/${caseId}/query`, { query, top_k: topK }).then((r) => r.data),
};
