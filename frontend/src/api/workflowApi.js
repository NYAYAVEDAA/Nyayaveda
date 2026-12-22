import api from "./client";

export const workflowApi = {
  getDashboard: (params = {}) => api.get("/workflow/dashboard", { params }).then((r) => r.data),
  transitionStatus: (caseId, payload) =>
    api.post(`/workflow/cases/${caseId}/status`, payload).then((r) => r.data),
  getStatusHistory: (caseId) =>
    api.get(`/workflow/cases/${caseId}/status-history`).then((r) => r.data),
  closeCase: (caseId, reason) =>
    api.post(`/workflow/cases/${caseId}/close`, { reason }).then((r) => r.data),
  reopenCase: (caseId, reason) =>
    api.post(`/workflow/cases/${caseId}/reopen`, { reason }).then((r) => r.data),
  archiveCase: (caseId, reason) =>
    api.post(`/workflow/cases/${caseId}/archive`, { reason }).then((r) => r.data),

  createHearing: (caseId, payload) =>
    api.post(`/workflow/cases/${caseId}/hearings`, payload).then((r) => r.data),
  listCaseHearings: (caseId) =>
    api.get(`/workflow/cases/${caseId}/hearings`).then((r) => r.data),
  getHearingCalendar: () => api.get("/workflow/hearings/calendar").then((r) => r.data),
  updateHearing: (hearingId, payload) =>
    api.patch(`/workflow/hearings/${hearingId}`, payload).then((r) => r.data),
  confirmHearingDate: (hearingId) =>
    api.post(`/workflow/hearings/${hearingId}/confirm-date`).then((r) => r.data),

  createDeadline: (caseId, payload) =>
    api.post(`/workflow/cases/${caseId}/deadlines`, payload).then((r) => r.data),
  listDeadlines: (caseId) =>
    api.get(`/workflow/cases/${caseId}/deadlines`).then((r) => r.data),
  updateDeadline: (deadlineId, payload) =>
    api.patch(`/workflow/deadlines/${deadlineId}`, payload).then((r) => r.data),
  confirmDeadline: (deadlineId) =>
    api.post(`/workflow/deadlines/${deadlineId}/confirm`).then((r) => r.data),
  dispatchReminders: () => api.post("/workflow/reminders/dispatch").then((r) => r.data),

  createTask: (caseId, payload) =>
    api.post(`/workflow/cases/${caseId}/tasks`, payload).then((r) => r.data),
  listTasks: (caseId) => api.get(`/workflow/cases/${caseId}/tasks`).then((r) => r.data),
  updateTask: (taskId, payload) => api.patch(`/workflow/tasks/${taskId}`, payload).then((r) => r.data),
  reviewTask: (taskId, payload) => api.post(`/workflow/tasks/${taskId}/review`, payload).then((r) => r.data),
  addTaskComment: (taskId, comment_text) =>
    api.post(`/workflow/tasks/${taskId}/comments`, { comment_text }).then((r) => r.data),
  listTaskComments: (taskId) =>
    api.get(`/workflow/tasks/${taskId}/comments`).then((r) => r.data),
  getJuniorProgress: (caseId) =>
    api.get(`/workflow/cases/${caseId}/junior-progress`).then((r) => r.data),

  getTimeline: (caseId) => api.get(`/workflow/cases/${caseId}/timeline`).then((r) => r.data),

  createClient: (payload) => api.post("/workflow/clients", payload).then((r) => r.data),
  listClients: () => api.get("/workflow/clients").then((r) => r.data),
  linkClientToCase: (caseId, payload) =>
    api.post(`/workflow/cases/${caseId}/client-link`, payload).then((r) => r.data),
  listClientCases: (clientId) => api.get(`/workflow/clients/${clientId}/cases`).then((r) => r.data),

  listNotifications: (unreadOnly = false) =>
    api.get("/workflow/notifications", { params: { unread_only: unreadOnly } }).then((r) => r.data),
  markRead: (notificationId) =>
    api.post(`/workflow/notifications/${notificationId}/read`).then((r) => r.data),
  getPreferences: () => api.get("/workflow/notifications/preferences").then((r) => r.data),
  updatePreferences: (payload) =>
    api.put("/workflow/notifications/preferences", payload).then((r) => r.data),

  runAiAssistant: (caseId) =>
    api.post(`/workflow/cases/${caseId}/ai-assistant`).then((r) => r.data),
  confirmSuggestedTask: (caseId, payload) =>
    api.post(`/workflow/cases/${caseId}/confirm-suggested-task`, payload).then((r) => r.data),
};
