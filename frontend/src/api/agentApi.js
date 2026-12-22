import api from "./client";

export const agentApi = {
  runCaseUnderstanding: (caseId, focusInstructions = null) =>
    api
      .post(`/agents/cases/${caseId}/understand`, {
        focus_instructions: focusInstructions || null,
      })
      .then((r) => r.data),
  runLegalResearch: (caseId, focusInstructions = null) =>
    api
      .post(`/agents/cases/${caseId}/research`, {
        focus_instructions: focusInstructions || null,
      })
      .then((r) => r.data),
  runEvidenceMapping: (caseId, focusInstructions = null) =>
    api
      .post(`/agents/cases/${caseId}/evidence-map`, {
        focus_instructions: focusInstructions || null,
      })
      .then((r) => r.data),
  runGapAnalysis: (caseId, focusInstructions = null) =>
    api
      .post(`/agents/cases/${caseId}/gap-analysis`, {
        focus_instructions: focusInstructions || null,
      })
      .then((r) => r.data),
  runPipeline: (caseId, focusInstructions = null) =>
    api
      .post(`/agents/cases/${caseId}/run-pipeline`, {
        focus_instructions: focusInstructions || null,
      })
      .then((r) => r.data),
  listRuns: (caseId, agent = null) =>
    api
      .get(`/agents/cases/${caseId}/runs`, { params: agent ? { agent } : {} })
      .then((r) => r.data),
  getRegistry: () => api.get("/orchestrator/registry").then((r) => r.data),
  orchestrate: (caseId, payload) =>
    api.post(`/orchestrator/cases/${caseId}/run`, payload).then((r) => r.data),
  listOrchestrations: (caseId) =>
    api.get(`/orchestrator/cases/${caseId}/runs`).then((r) => r.data),
  getOrchestration: (orchestrationId) =>
    api.get(`/orchestrator/${orchestrationId}`).then((r) => r.data),
  approveOrchestration: (orchestrationId, payload) =>
    api.post(`/orchestrator/${orchestrationId}/approve`, payload).then((r) => r.data),
  retryOrchestration: (orchestrationId) =>
    api.post(`/orchestrator/${orchestrationId}/retry`).then((r) => r.data),
  cancelOrchestration: (orchestrationId) =>
    api.post(`/orchestrator/${orchestrationId}/cancel`).then((r) => r.data),
};
