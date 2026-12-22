import { useEffect, useState } from "react";
import {
  Workflow,
  Play,
  CheckCircle2,
  XCircle,
  RotateCcw,
  Ban,
  ShieldCheck,
  AlertTriangle,
  Clock,
} from "lucide-react";
import { agentApi } from "../api/agentApi";

const STATUS_STYLES = {
  completed: "bg-emerald-100 text-emerald-800",
  running: "bg-indigo-100 text-indigo-800",
  waiting_for_review: "bg-amber-100 text-amber-800",
  waiting_for_approval: "bg-amber-100 text-amber-800",
  partially_completed: "bg-orange-100 text-orange-800",
  failed: "bg-red-100 text-red-700",
  cancelled: "bg-slate-200 text-slate-700",
  pending: "bg-slate-100 text-slate-600",
};

const DRAFT_TYPES = [
  "Bail Application",
    "Police Custody Objections",
  "Petition",
  "Legal Notice",
  "Affidavit",
  "Reply",
  "Case Summary",
  "Legal Opinion",
];

export function OrchestratorTab({ caseId, canApprove, onWorkspaceReload, setError, setBanner }) {
  const [requestText, setRequestText] = useState("Analyze this case and prepare a legal draft");
  const [documentType, setDocumentType] = useState("Bail Application");
  const [requireApproval, setRequireApproval] = useState(true);
  const [history, setHistory] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [running, setRunning] = useState(false);
  const [reviewNotes, setReviewNotes] = useState("");
  const [expandedAgent, setExpandedAgent] = useState(null);

  const loadHistory = async () => {
    try {
      const rows = await agentApi.listOrchestrations(caseId);
      setHistory(rows);
      if (rows.length > 0 && !selectedId) {
        setSelectedId(rows[0].orchestration_id);
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load orchestration history.");
    }
  };

  useEffect(() => {
    loadHistory();
  }, [caseId]);

  const active = history.find((h) => h.orchestration_id === selectedId) || history[0] || null;

  const upsertRun = (updated) => {
    setHistory((prev) => {
      const exists = prev.some((x) => x.orchestration_id === updated.orchestration_id);
      return exists
        ? prev.map((x) => (x.orchestration_id === updated.orchestration_id ? updated : x))
        : [updated, ...prev];
    });
    setSelectedId(updated.orchestration_id);
  };

  const handleRun = async (e) => {
    e.preventDefault();
    setRunning(true);
    setError("");
    setBanner("");
    try {
      const res = await agentApi.orchestrate(caseId, {
        request_text: requestText,
        document_type: documentType,
        language: "English",
        require_approval_before_draft: requireApproval,
      });
      upsertRun(res);
      setBanner(`Orchestration #${res.orchestration_id} finished with status: ${res.status}.`);
      onWorkspaceReload();
    } catch (err) {
      setError(err.response?.data?.detail || "Orchestration failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleApprove = async (decision) => {
    if (!active) return;
    setError("");
    setBanner("");
    try {
      const updated = await agentApi.approveOrchestration(active.orchestration_id, {
        decision,
        review_notes: reviewNotes.trim() || null,
        execute_pending_draft: decision === "approved",
      });
      upsertRun(updated);
      setBanner(`Orchestration #${updated.orchestration_id} ${decision}.`);
      onWorkspaceReload();
    } catch (err) {
      setError(err.response?.data?.detail || "Approval action failed.");
    }
  };

  const handleRetry = async () => {
    if (!active) return;
    setError("");
    try {
      const updated = await agentApi.retryOrchestration(active.orchestration_id);
      upsertRun(updated);
      setBanner(`Retried failed tasks in Orchestration #${updated.orchestration_id}.`);
      onWorkspaceReload();
    } catch (err) {
      setError(err.response?.data?.detail || "Retry failed.");
    }
  };

  const handleCancel = async () => {
    if (!active) return;
    setError("");
    try {
      const updated = await agentApi.cancelOrchestration(active.orchestration_id);
      upsertRun(updated);
      setBanner(`Orchestration #${updated.orchestration_id} cancelled.`);
    } catch (err) {
      setError(err.response?.data?.detail || "Cancel failed.");
    }
  };

  const completedTasks = active ? active.execution_plan.filter((t) => t.status === "completed").length : 0;
  const totalTasks = active ? active.execution_plan.length : 0;
  const progressPct = totalTasks > 0 ? Math.round((completedTasks / totalTasks) * 100) : 0;

  return (
    <div className="space-y-6">
      <form
        onSubmit={handleRun}
        className="space-y-3 rounded-2xl border border-indigo-200 bg-indigo-50/50 p-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <Workflow className="h-5 w-5 text-indigo-700" />
            Central Multi-Agent AI Orchestrator
          </h2>
          <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={requireApproval}
              onChange={(e) => setRequireApproval(e.target.checked)}
              className="rounded border-slate-300"
            />
            Require lawyer approval gate before drafting
          </label>
        </div>

        <div className="flex flex-wrap gap-3">
          <input
            required
            minLength={4}
            value={requestText}
            onChange={(e) => setRequestText(e.target.value)}
            placeholder="e.g., Analyze this case, detect contradictions, and prepare a legal draft..."
            className="min-w-[260px] flex-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm"
          />
          <select
            value={documentType}
            onChange={(e) => setDocumentType(e.target.value)}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {DRAFT_TYPES.map((dt) => (
              <option key={dt} value={dt}>
                {dt}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={running}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
          >
            <Play className="h-4 w-4" />
            {running ? "Orchestrating..." : "Plan & Execute"}
          </button>
        </div>
      </form>

      {history.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold uppercase text-slate-500">Execution History:</span>
          {history.map((h) => (
            <button
              key={h.orchestration_id}
              onClick={() => setSelectedId(h.orchestration_id)}
              className={`rounded-lg border px-3 py-1 text-xs font-medium ${
                active?.orchestration_id === h.orchestration_id
                  ? "border-indigo-700 bg-indigo-700 text-white"
                  : "border-slate-200 bg-white text-slate-700"
              }`}
            >
              #{h.orchestration_id} • {h.detected_intent} ({h.status})
            </button>
          ))}
        </div>
      )}

      {!active ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Submit a legal workflow instruction above to generate an execution plan, run dependent agents, and review consolidated outputs.
        </div>
      ) : (
        <div className="space-y-5">
          {/* Status + Progress */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-base font-bold text-slate-900">
                    Orchestration #{active.orchestration_id} ({active.detected_intent})
                  </h3>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      STATUS_STYLES[active.status] || "bg-slate-100 text-slate-700"
                    }`}
                  >
                    {active.status}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                    Review: {active.review_status}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-600">{active.user_request}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                {active.execution_plan.some((t) => t.status === "failed") &&
                  active.status !== "cancelled" && (
                    <button
                      onClick={handleRetry}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      Retry Failed Tasks
                    </button>
                  )}
                {active.status !== "cancelled" && active.status !== "completed" && (
                  <button
                    onClick={handleCancel}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Ban className="h-3.5 w-3.5" />
                    Cancel
                  </button>
                )}
              </div>
            </div>

            <div className="mt-4">
              <div className="flex justify-between text-xs text-slate-600">
                <span>Execution Progress</span>
                <span>
                  {completedTasks} / {totalTasks} tasks completed ({progressPct}%)
                </span>
              </div>
              <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full bg-indigo-600 transition-all"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
            </div>

            {active.error_summary && (
              <div className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                <strong>Errors:</strong> {active.error_summary}
              </div>
            )}
          </div>

          {/* Execution Plan & Individual Agent Outputs */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="font-semibold text-slate-900">Execution Plan & Agent Tasks</h3>
            <div className="mt-3 space-y-2.5">
              {active.execution_plan.map((task) => {
                const agentOut = active.consolidated_output?.agent_outputs?.[task.agent_key];
                const isOpen = expandedAgent === task.task_id;
                return (
                  <div key={task.task_id} className="rounded-xl border border-slate-200 p-3.5 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-semibold text-slate-900">{task.agent_name}</span>
                        <span className="ml-2 text-xs text-slate-500">{task.purpose}</span>
                        {task.depends_on?.length > 0 && (
                          <div className="text-xs text-slate-400">
                            Depends on: {task.depends_on.join(", ")}
                          </div>
                        )}
                      </div>
                      <div className="flex items-center gap-2 text-xs">
                        {task.duration_ms != null && (
                          <span className="inline-flex items-center gap-1 text-slate-500">
                            <Clock className="h-3 w-3" />
                            {task.duration_ms}ms
                          </span>
                        )}
                        <span className="text-slate-500">Attempts: {task.attempts}</span>
                        <span
                          className={`rounded px-2 py-0.5 font-semibold ${
                            STATUS_STYLES[task.status] || "bg-slate-100 text-slate-600"
                          }`}
                        >
                          {task.status}
                        </span>
                        {agentOut && (
                          <button
                            onClick={() => setExpandedAgent(isOpen ? null : task.task_id)}
                            className="rounded border border-slate-300 px-2 py-0.5 font-medium text-indigo-700"
                          >
                            {isOpen ? "Hide Output" : "View Output"}
                          </button>
                        )}
                      </div>
                    </div>
                    {task.error && <p className="mt-1.5 text-xs text-red-600">{task.error}</p>}
                    {isOpen && agentOut && (
                      <pre className="mt-3 max-h-64 overflow-auto rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
                        {JSON.stringify(agentOut, null, 2)}
                      </pre>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Validation Report & Consolidated Output */}
          {active.validation_report && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="flex items-center gap-2 font-semibold text-slate-900">
                <ShieldCheck className="h-4 w-4 text-emerald-700" />
                Output Validation & Consolidated Analysis
              </h3>
              <p className="mt-2 text-sm text-slate-700">
                {active.consolidated_output?.summary}
              </p>
              <div className="mt-3 grid gap-3 sm:grid-cols-2 text-xs">
                <div className="rounded-lg bg-slate-50 p-3">
                  <div className="font-semibold text-slate-800">Verified vs Unverified</div>
                  <p className="mt-1 text-slate-600">
                    Verified: {active.validation_report.verified_findings?.length || 0} • Unverified:{" "}
                    {active.validation_report.unverified_findings?.length || 0}
                  </p>
                  <p className="mt-1 text-slate-600">
                    Doc Refs Valid: {active.validation_report.document_refs_verified ? "Yes" : "No"} • Page Refs:{" "}
                    {active.validation_report.page_refs_verified ? "Yes" : "No"}
                  </p>
                </div>
                <div className="rounded-lg bg-amber-50 p-3">
                  <div className="flex items-center gap-1 font-semibold text-amber-900">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Conflicts & Uncertainty ({active.validation_report.conflicting_findings?.length || 0})
                  </div>
                  {(active.validation_report.uncertainty_notes || []).slice(0, 3).map((n, i) => (
                    <div key={i} className="mt-1 text-amber-800">
                      • {n}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Lawyer Approval Controls */}
          {canApprove && active.status !== "cancelled" && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="font-semibold text-slate-900">Lawyer Verification & Approval Gate</h3>
              <p className="mt-1 text-xs text-slate-600">
                Approve orchestrated findings to mark them lawyer-verified and trigger any awaiting draft step.
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <input
                  placeholder="Optional verification notes..."
                  value={reviewNotes}
                  onChange={(e) => setReviewNotes(e.target.value)}
                  className="min-w-[240px] flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
                <button
                  onClick={() => handleApprove("approved")}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-800"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Approve & Resume Draft
                </button>
                <button
                  onClick={() => handleApprove("rejected")}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white hover:bg-red-700"
                >
                  <XCircle className="h-4 w-4" />
                  Reject Run
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
