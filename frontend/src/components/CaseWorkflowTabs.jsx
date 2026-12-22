import { useEffect, useState } from "react";
import {
  Calendar,
  CheckCircle2,
  Clock,
  ListChecks,
  Sparkles,
  UserCheck,
  History,
  AlertTriangle,
  Plus,
} from "lucide-react";
import { workflowApi } from "../api/workflowApi";

export function CaseHearingsTab({ caseId, caseMembers, courtNameDefault, setError, setBanner }) {
  const [hearings, setHearings] = useState([]);
  const [form, setForm] = useState({
    court_name: courtNameDefault || "High Court",
    court_location: "",
    hearing_date: new Date(Date.now() + 86400000 * 3).toISOString().slice(0, 16),
    date_confirmation_status: "confirmed",
    hearing_type: "Arguments",
    purpose: "",
    assigned_advocate_id: "",
  });

  const loadHearings = async () => {
    try {
      setHearings(await workflowApi.listCaseHearings(caseId));
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load court hearings.");
    }
  };

  useEffect(() => {
    loadHearings();
  }, [caseId]);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await workflowApi.createHearing(caseId, {
        ...form,
        hearing_date: new Date(form.hearing_date).toISOString(),
        assigned_advocate_id: form.assigned_advocate_id ? Number(form.assigned_advocate_id) : null,
      });
      setForm({ ...form, purpose: "" });
      setBanner("Court hearing entry logged.");
      loadHearings();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not schedule hearing.");
    }
  };

  const handleConfirm = async (hearingId) => {
    try {
      await workflowApi.confirmHearingDate(hearingId);
      setBanner("Hearing date marked officially CONFIRMED.");
      loadHearings();
    } catch (err) {
      setError(err.response?.data?.detail || "Confirmation failed.");
    }
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleCreate} className="space-y-3 rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5">
        <h3 className="flex items-center gap-2 font-semibold text-slate-900">
          <Calendar className="h-5 w-5 text-indigo-700" />
          Court Hearing Management
        </h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <input
            required
            placeholder="Court Name"
            value={form.court_name}
            onChange={(e) => setForm({ ...form, court_name: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          />
          <input
            type="datetime-local"
            required
            value={form.hearing_date}
            onChange={(e) => setForm({ ...form, hearing_date: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          />
          <select
            value={form.date_confirmation_status}
            onChange={(e) => setForm({ ...form, date_confirmation_status: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="confirmed">Officially Confirmed Date</option>
            <option value="proposed">Proposed Date</option>
            <option value="ai_extracted">AI-Extracted Date (Needs Verification)</option>
          </select>
          <input
            placeholder="Hearing Type (Bail / Arguments / Evidence)"
            value={form.hearing_type}
            onChange={(e) => setForm({ ...form, hearing_type: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          />
          <select
            value={form.assigned_advocate_id}
            onChange={(e) => setForm({ ...form, assigned_advocate_id: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">Assign Case Owner / Lead</option>
            {caseMembers.map((m) => (
              <option key={m.user_id} value={m.user_id}>
                {m.user_name} ({m.role})
              </option>
            ))}
          </select>
          <button
            type="submit"
            className="rounded-xl bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800"
          >
            Log Court Hearing
          </button>
        </div>
        <input
          required
          minLength={3}
          placeholder="Hearing purpose & relief sought..."
          value={form.purpose}
          onChange={(e) => setForm({ ...form, purpose: e.target.value })}
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        />
      </form>

      <div className="space-y-3">
        {hearings.map((h) => (
          <div key={h.hearing_id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-slate-900">
                    {new Date(h.hearing_date).toLocaleString()} — {h.court_name}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                      h.date_confirmation_status === "confirmed"
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-amber-100 text-amber-800"
                    }`}
                  >
                    {h.date_confirmation_status.replaceAll("_", " ")}
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                    {h.status}
                  </span>
                </div>
                <p className="mt-1 text-sm text-slate-700">
                  <strong>{h.hearing_type}:</strong> {h.purpose}
                </p>
              </div>
              {h.date_confirmation_status !== "confirmed" && (
                <button
                  onClick={() => handleConfirm(h.hearing_id)}
                  className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
                >
                  Confirm Date
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function CaseTasksDeadlinesTab({ caseId, caseMembers, canManageCase, setError, setBanner }) {
  const [tasks, setTasks] = useState([]);
  const [deadlines, setDeadlines] = useState([]);
  const [juniorProgress, setJuniorProgress] = useState([]);
  const [taskForm, setTaskForm] = useState({
    title: "",
    priority: "medium",
    assigned_to: "",
    instructions: "",
    due_at: "",
  });
  const [dlForm, setDlForm] = useState({
    title: "",
    deadline_type: "filing",
    due_at: new Date(Date.now() + 86400000 * 5).toISOString().slice(0, 16),
    statutory_source: "",
    priority: "high",
  });

  const loadAll = async () => {
    try {
      const [tRows, dRows] = await Promise.all([
        workflowApi.listTasks(caseId),
        workflowApi.listDeadlines(caseId),
      ]);
      setTasks(tRows);
      setDeadlines(dRows);
      if (canManageCase) {
        try {
          setJuniorProgress(await workflowApi.getJuniorProgress(caseId));
        } catch {
          setJuniorProgress([]);
        }
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load tasks & deadlines.");
    }
  };

  useEffect(() => {
    loadAll();
  }, [caseId]);

  const handleCreateTask = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await workflowApi.createTask(caseId, {
        title: taskForm.title,
        priority: taskForm.priority,
        assigned_to: taskForm.assigned_to ? Number(taskForm.assigned_to) : null,
        instructions: taskForm.instructions || null,
        due_at: taskForm.due_at ? new Date(taskForm.due_at).toISOString() : null,
      });
      setTaskForm({ title: "", priority: "medium", assigned_to: "", instructions: "", due_at: "" });
      setBanner("Task assigned.");
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Task creation failed.");
    }
  };

  const handleCreateDeadline = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await workflowApi.createDeadline(caseId, {
        ...dlForm,
        due_at: new Date(dlForm.due_at).toISOString(),
        statutory_source: dlForm.statutory_source || null,
        requires_lawyer_confirmation: Boolean(dlForm.statutory_source),
      });
      setDlForm({ ...dlForm, title: "", statutory_source: "" });
      setBanner("Deadline registered.");
      loadAll();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not add deadline.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form onSubmit={handleCreateTask} className="space-y-3 rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5">
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <ListChecks className="h-5 w-5 text-indigo-700" />
            Task Assignment & Senior Review
          </h3>
          <input
            required
            placeholder="Task Title (e.g. Verify Sec. 63 BSA Certificate)"
            value={taskForm.title}
            onChange={(e) => setTaskForm({ ...taskForm, title: e.target.value })}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          />
          <div className="grid grid-cols-2 gap-2">
            <select
              value={taskForm.assigned_to}
              onChange={(e) => setTaskForm({ ...taskForm, assigned_to: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Unassigned</option>
              {caseMembers.map((m) => (
                <option key={m.user_id} value={m.user_id}>
                  {m.user_name} ({m.role})
                </option>
              ))}
            </select>
            <select
              value={taskForm.priority}
              onChange={(e) => setTaskForm({ ...taskForm, priority: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="urgent">Urgent</option>
            </select>
          </div>
          <input
            type="datetime-local"
            value={taskForm.due_at}
            onChange={(e) => setTaskForm({ ...taskForm, due_at: e.target.value })}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          />
          <button type="submit" className="rounded-xl bg-indigo-700 px-4 py-2 text-sm font-semibold text-white">
            Create & Assign Task
          </button>
        </form>

        <form onSubmit={handleCreateDeadline} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <Clock className="h-5 w-5 text-amber-700" />
            Deadline & Statutory Limitation Manager
          </h3>
          <input
            required
            placeholder="Deadline Title (e.g. Written Statement Filing)"
            value={dlForm.title}
            onChange={(e) => setDlForm({ ...dlForm, title: e.target.value })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="grid grid-cols-2 gap-2">
            <select
              value={dlForm.deadline_type}
              onChange={(e) => setDlForm({ ...dlForm, deadline_type: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="filing">Filing Deadline</option>
              <option value="document_submission">Document Submission</option>
              <option value="court_ordered">Court Ordered</option>
              <option value="internal_review">Internal Review</option>
              <option value="client_response">Client Response</option>
            </select>
            <input
              type="datetime-local"
              required
              value={dlForm.due_at}
              onChange={(e) => setDlForm({ ...dlForm, due_at: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <input
            placeholder="Optional Statutory Source (e.g. Order VIII Rule 1 CPC)"
            value={dlForm.statutory_source}
            onChange={(e) => setDlForm({ ...dlForm, statutory_source: e.target.value })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button type="submit" className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white">
            Register Deadline
          </button>
        </form>
      </div>

      {juniorProgress.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <h4 className="mb-2 text-xs font-semibold uppercase text-slate-500">Team & Junior Progress Tracker</h4>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            {juniorProgress.map((jp) => (
              <div key={jp.user_id} className="rounded-lg bg-slate-50 p-3 text-xs">
                <div className="font-semibold text-slate-900">{jp.user_name}</div>
                <div className="text-slate-500">
                  Completed: {jp.completed_tasks}/{jp.total_tasks} • Under Review: {jp.under_review_tasks}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="space-y-2">
        <h4 className="text-sm font-semibold text-slate-800">Active Case Tasks ({tasks.length})</h4>
        {tasks.map((t) => (
          <div key={t.task_id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3.5 text-sm">
            <div>
              <div className="font-semibold text-slate-900">
                {t.title} <span className="rounded bg-slate-100 px-2 py-0.5 text-xs uppercase">{t.status}</span>
              </div>
              <div className="text-xs text-slate-500">
                Assignee: {t.assignee_name || "Unassigned"} • Priority: {t.priority}
              </div>
            </div>
            <div className="flex gap-2">
              {["assigned", "in_progress", "pending"].includes(t.status) && (
                <button
                  onClick={async () => {
                    await workflowApi.updateTask(t.task_id, { status: "under_review" });
                    setBanner("Task submitted for Senior Counsel review.");
                    loadAll();
                  }}
                  className="rounded-lg bg-amber-600 px-3 py-1 text-xs font-semibold text-white"
                >
                  Submit for Review
                </button>
              )}
              {canManageCase && t.status === "under_review" && (
                <>
                  <button
                    onClick={async () => {
                      await workflowApi.reviewTask(t.task_id, { decision: "completed", review_notes: "Approved" });
                      setBanner("Task approved.");
                      loadAll();
                    }}
                    className="rounded-lg bg-emerald-700 px-3 py-1 text-xs font-semibold text-white"
                  >
                    Approve
                  </button>
                  <button
                    onClick={async () => {
                      await workflowApi.reviewTask(t.task_id, { decision: "rejected", review_notes: "Revise" });
                      setBanner("Task returned for revision.");
                      loadAll();
                    }}
                    className="rounded-lg bg-red-600 px-3 py-1 text-xs font-semibold text-white"
                  >
                    Reject
                  </button>
                </>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="space-y-2">
        <h4 className="text-sm font-semibold text-slate-800">Deadlines ({deadlines.length})</h4>
        {deadlines.map((dl) => (
          <div key={dl.deadline_id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3.5 text-sm">
            <div>
              <div className="font-semibold text-slate-900">
                {dl.title} — Due {new Date(dl.due_at).toLocaleDateString()}
              </div>
              <div className="text-xs text-slate-500">
                Status: {dl.status} • Reminder: {dl.reminder_status}
                {dl.statutory_source && ` • Source: ${dl.statutory_source}`}
              </div>
            </div>
            <div className="flex gap-2">
              {canManageCase && dl.requires_lawyer_confirmation && !dl.confirmed_at && (
                <button
                  onClick={async () => {
                    await workflowApi.confirmDeadline(dl.deadline_id);
                    setBanner("Statutory deadline confirmed.");
                    loadAll();
                  }}
                  className="rounded-lg bg-indigo-700 px-3 py-1 text-xs font-semibold text-white"
                >
                  Confirm Statutory Date
                </button>
              )}
              {dl.status !== "completed" && (
                <button
                  onClick={async () => {
                    await workflowApi.updateDeadline(dl.deadline_id, { status: "completed" });
                    loadAll();
                  }}
                  className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold"
                >
                  Mark Complete
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function CaseTimelineTab({ caseId, setError }) {
  const [timeline, setTimeline] = useState([]);
  const [history, setHistory] = useState([]);

  useEffect(() => {
    Promise.all([workflowApi.getTimeline(caseId), workflowApi.getStatusHistory(caseId)])
      .then(([tl, sh]) => {
        setTimeline(tl);
        setHistory(sh);
      })
      .catch((err) => setError(err.response?.data?.detail || "Failed to load timeline."));
  }, [caseId]);

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-5">
        <h3 className="mb-3 flex items-center gap-2 font-semibold text-slate-900">
          <History className="h-5 w-5 text-indigo-700" />
          Case Status History ({history.length})
        </h3>
        {history.length === 0 ? (
          <p className="text-xs text-slate-500">No lifecycle transitions logged yet.</p>
        ) : (
          <div className="space-y-2">
            {history.map((h) => (
              <div key={h.history_id} className="rounded-lg bg-slate-50 p-2.5 text-xs">
                <strong>{h.from_status} → {h.to_status}</strong> ({h.reason || "Update"}) •{" "}
                {h.actor_name || "Counsel"} on {new Date(h.changed_at).toLocaleString()}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-5">
        <h3 className="mb-3 font-semibold text-slate-900">Unified Case Activity Timeline ({timeline.length})</h3>
        <div className="space-y-2">
          {timeline.map((ev, idx) => (
            <div key={idx} className="flex items-start justify-between gap-3 rounded-lg border border-slate-100 p-3 text-xs">
              <div>
                <span className="rounded bg-indigo-50 px-2 py-0.5 font-semibold uppercase text-indigo-700">
                  {ev.event_type.replaceAll("_", " ")}
                </span>{" "}
                <span className="text-slate-800">{ev.description}</span>
              </div>
              <span className="shrink-0 text-slate-400">{new Date(ev.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function CaseClientAiTab({ caseId, canManageCase, setError, setBanner }) {
  const [aiData, setAiData] = useState(null);
  const [runningAi, setRunningAi] = useState(false);
  const [clients, setClients] = useState([]);
  const [clientForm, setClientForm] = useState({ full_name: "", email: "", phone: "", communication_preference: "email" });

  useEffect(() => {
    workflowApi.listClients().then(setClients).catch(() => {});
  }, [caseId]);

  const handleRunAssistant = async () => {
    setRunningAi(true);
    setError("");
    try {
      setAiData(await workflowApi.runAiAssistant(caseId));
    } catch (err) {
      setError(err.response?.data?.detail || "AI workflow assistant failed.");
    } finally {
      setRunningAi(false);
    }
  };

  const handleCreateAndLinkClient = async (e) => {
    e.preventDefault();
    setError("");
    try {
      const c = await workflowApi.createClient(clientForm);
      if (canManageCase) {
        await workflowApi.linkClientToCase(caseId, {
          client_id: c.client_id,
          communication_preference: clientForm.communication_preference,
        });
      }
      setClients(await workflowApi.listClients());
      setClientForm({ full_name: "", email: "", phone: "", communication_preference: "email" });
      setBanner("Client record saved & linked cleanly.");
    } catch (err) {
      setError(err.response?.data?.detail || "Client creation failed.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="flex items-center gap-2 font-semibold text-slate-900">
              <Sparkles className="h-5 w-5 text-indigo-700" />
              AI-Assisted Case Readiness & Workflow Advisor
            </h3>
            <p className="text-xs text-slate-600">
              Generates grounded hearing checklists, missing document alerts, and follow-up task recommendations requiring human confirmation.
            </p>
          </div>
          <button
            onClick={handleRunAssistant}
            disabled={runningAi}
            className="rounded-xl bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800"
          >
            {runningAi ? "Analyzing Case..." : "Run Case Readiness Check"}
          </button>
        </div>

        {aiData && (
          <div className="mt-4 space-y-3 rounded-xl bg-white p-4 text-sm border border-indigo-100">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-slate-900">Readiness:</span>
              <span className="rounded bg-indigo-100 px-2.5 py-0.5 text-xs font-bold uppercase text-indigo-800">
                {aiData.readiness_status.replaceAll("_", " ")}
              </span>
            </div>
            <p className="text-slate-700">{aiData.case_progress_summary}</p>
            <div className="text-xs text-slate-600">
              <strong>Checklist:</strong>
              <ul className="mt-1 list-disc pl-5">
                {aiData.hearing_prep_checklist.map((c, i) => <li key={i}>{c}</li>)}
              </ul>
            </div>
            {aiData.suggested_followup_tasks.length > 0 && (
              <div className="space-y-2 border-t pt-3">
                <div className="text-xs font-semibold uppercase text-slate-500">Suggested Follow-up Tasks (Confirmation Required)</div>
                {aiData.suggested_followup_tasks.map((st, idx) => (
                  <div key={idx} className="flex items-center justify-between gap-2 rounded-lg bg-slate-50 p-2.5 text-xs">
                    <span><strong>[{st.priority.toUpperCase()}] {st.title}</strong> — {st.rationale}</span>
                    <button
                      onClick={async () => {
                        await workflowApi.confirmSuggestedTask(caseId, { title: st.title, priority: st.priority });
                        setBanner(`Confirmed & created official task: ${st.title}`);
                      }}
                      className="shrink-0 rounded bg-emerald-700 px-2.5 py-1 font-semibold text-white"
                    >
                      Confirm & Create Task
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      <form onSubmit={handleCreateAndLinkClient} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
        <h3 className="flex items-center gap-2 font-semibold text-slate-900">
          <UserCheck className="h-5 w-5 text-indigo-700" />
          Client CRM & Case Link ({clients.length} total client profiles)
        </h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <input
            required
            placeholder="Client Full Name"
            value={clientForm.full_name}
            onChange={(e) => setClientForm({ ...clientForm, full_name: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="email"
            placeholder="Client Email"
            value={clientForm.email}
            onChange={(e) => setClientForm({ ...clientForm, email: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            placeholder="Phone"
            value={clientForm.phone}
            onChange={(e) => setClientForm({ ...clientForm, phone: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button type="submit" className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white">
            Save & Link Client
          </button>
        </div>
      </form>
    </div>
  );
}
