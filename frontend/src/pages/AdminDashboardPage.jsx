import { useEffect, useState } from "react";
import {
  CheckCircle2,
  XCircle,
  FileDown,
  Shield,
  Users,
  ScrollText,
  BrainCircuit,
  UserPlus,
} from "lucide-react";
import { adminApi } from "../api/adminApi";

export default function AdminDashboardPage() {
  const [tab, setTab] = useState("verifications");
  const [lawyers, setLawyers] = useState([]);
  const [users, setUsers] = useState([]);
  const [logs, setLogs] = useState([]);
  const [aiRuns, setAiRuns] = useState([]);
  const [onboardingRows, setOnboardingRows] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [notesByLawyer, setNotesByLawyer] = useState({});
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");

  const loadData = async () => {
    setError("");
    try {
      const [lawyerData, userData, logData, aiRunData, onboardingData] = await Promise.all([
        adminApi.listLawyers(statusFilter ? { verification_status: statusFilter } : {}),
        adminApi.listUsers(),
        adminApi.listAuditLogs({ limit: 100 }),
        adminApi.listAiRuns({ limit: 100 }),
        adminApi.listOnboarding(),
      ]);
      setLawyers(lawyerData);
      setUsers(userData);
      setLogs(logData);
      setAiRuns(aiRunData);
      setOnboardingRows(onboardingData);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load admin data.");
    }
  };

  useEffect(() => {
    loadData();
  }, [statusFilter]);

  const handleVerifyDecision = async (lawyerId, decision) => {
    setError("");
    setBanner("");
    try {
      await adminApi.verifyLawyer(lawyerId, {
        verification_status: decision,
        verification_notes: notesByLawyer[lawyerId] || null,
      });
      setBanner(`Lawyer #${lawyerId} marked as ${decision}.`);
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Verification update failed.");
    }
  };

  const handleDownloadDoc = async (lawyer) => {
    try {
      const res = await adminApi.downloadDocument(lawyer.lawyer_id);
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = lawyer.verification_doc_name || `lawyer_${lawyer.lawyer_id}_doc`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch {
      setError("Could not download verification document.");
    }
  };

  const handleUserChange = async (userId, field, value) => {
    setError("");
    setBanner("");
    try {
      await adminApi.updateUserRoleStatus(userId, { [field]: value });
      setBanner(`Updated user #${userId} ${field} to ${value}.`);
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "User update failed.");
    }
  };

  const handleExportAuditCsv = async () => {
    try {
      const res = await adminApi.exportAuditLogsCsv();
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = "nyaya_veda_audit_logs.csv";
      a.click();
      window.URL.revokeObjectURL(url);
    } catch {
      setError("Failed to export audit logs CSV.");
    }
  };

  const handleOnboardingDecision = async (onboardingId, decision) => {
    setError("");
    setBanner("");
    try {
      await adminApi.decideOnboarding(onboardingId, { approval_status: decision });
      setBanner(`Onboarding #${onboardingId} marked as ${decision}.`);
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update onboarding status.");
    }
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Admin Governance Console</h1>
          <p className="mt-1 text-sm text-slate-600">
            Verify lawyer credentials, manage RBAC roles & account statuses, and inspect audit logs.
          </p>
        </div>

        <div className="flex gap-2 rounded-xl border border-slate-200 bg-white p-1">
          <button
            onClick={() => setTab("verifications")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
              tab === "verifications" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <Shield className="h-4 w-4" />
            Lawyer Verifications ({lawyers.length})
          </button>
          <button
            onClick={() => setTab("users")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
              tab === "users" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <Users className="h-4 w-4" />
            Users & Roles ({users.length})
          </button>
          <button
            onClick={() => setTab("audit")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
              tab === "audit" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <ScrollText className="h-4 w-4" />
            Audit Logs ({logs.length})
          </button>
          <button
            onClick={() => setTab("ai_runs")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
              tab === "ai_runs" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <BrainCircuit className="h-4 w-4" />
            AI Runs ({aiRuns.length})
          </button>
          <button
            onClick={() => setTab("onboarding")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
              tab === "onboarding" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <UserPlus className="h-4 w-4" />
            Onboarding ({onboardingRows.length})
          </button>
        </div>
      </div>

      {banner && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {banner}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      {tab === "verifications" && (
        <div className="space-y-4">
          <div className="flex items-center gap-3">
            <label className="text-sm font-medium text-slate-700">Filter status:</label>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="">All Applications</option>
              <option value="under_review">Under Review</option>
              <option value="pending">Pending Doc</option>
              <option value="verified">Verified</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>

          {lawyers.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
              No lawyer applications found.
            </div>
          ) : (
            <div className="space-y-3">
              {lawyers.map((l) => (
                <div
                  key={l.lawyer_id}
                  className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
                >
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="text-lg font-semibold text-slate-900">{l.user_name}</h3>
                        <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold uppercase text-slate-700">
                          {l.user_role}
                        </span>
                        <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
                          {l.verification_status}
                        </span>
                      </div>
                      <p className="mt-1 text-sm text-slate-600">
                        {l.user_email} • {l.bar_council} •{" "}
                        <span className="font-mono font-medium">{l.enrollment_no}</span>
                      </p>
                      <p className="mt-1 text-sm text-slate-600">
                        {l.specialization} • {l.jurisdiction} • {l.location} ({l.experience_years} yrs)
                      </p>
                    </div>

                    {l.has_verification_doc ? (
                      <button
                        onClick={() => handleDownloadDoc(l)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <FileDown className="h-4 w-4" />
                        {l.verification_doc_name || "Download Document"}
                      </button>
                    ) : (
                      <span className="text-xs font-medium text-amber-700">
                        No document uploaded yet
                      </span>
                    )}
                  </div>

                  <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-3">
                    <input
                      placeholder="Optional verification notes..."
                      value={notesByLawyer[l.lawyer_id] ?? l.verification_notes ?? ""}
                      onChange={(e) =>
                        setNotesByLawyer({ ...notesByLawyer, [l.lawyer_id]: e.target.value })
                      }
                      className="min-w-[240px] flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                    <button
                      onClick={() => handleVerifyDecision(l.lawyer_id, "verified")}
                      disabled={!l.has_verification_doc}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-3.5 py-1.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-40"
                    >
                      <CheckCircle2 className="h-4 w-4" />
                      Approve & Verify
                    </button>
                    <button
                      onClick={() => handleVerifyDecision(l.lawyer_id, "rejected")}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3.5 py-1.5 text-sm font-semibold text-white hover:bg-red-700"
                    >
                      <XCircle className="h-4 w-4" />
                      Reject
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === "users" && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-3">ID</th>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u) => (
                <tr key={u.user_id}>
                  <td className="px-4 py-3 font-mono text-xs text-slate-500">{u.user_id}</td>
                  <td className="px-4 py-3 font-medium text-slate-900">{u.name}</td>
                  <td className="px-4 py-3 text-slate-600">{u.email}</td>
                  <td className="px-4 py-3">
                    <select
                      value={u.role}
                      onChange={(e) => handleUserChange(u.user_id, "role", e.target.value)}
                      className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                    >
                      <option value="public_user">public_user</option>
                      <option value="advocate">advocate</option>
                      <option value="senior">senior</option>
                      <option value="junior">junior</option>
                      <option value="admin">admin</option>
                    </select>
                  </td>
                  <td className="px-4 py-3">
                    <select
                      value={u.status}
                      onChange={(e) => handleUserChange(u.user_id, "status", e.target.value)}
                      className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                    >
                      <option value="active">active</option>
                      <option value="inactive">inactive</option>
                      <option value="suspended">suspended</option>
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "audit" && (
        <div className="space-y-3">
          <div className="flex justify-end">
            <button
              onClick={handleExportAuditCsv}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <FileDown className="h-4 w-4" />
              Export Audit CSV
            </button>
          </div>
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">User ID</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Resource</th>
                <th className="px-4 py-3">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((log) => (
                <tr key={log.log_id}>
                  <td className="whitespace-nowrap px-4 py-2.5 text-xs text-slate-500">
                    {new Date(log.timestamp).toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs">{log.user_id ?? "—"}</td>
                  <td className="px-4 py-2.5 font-mono text-xs font-semibold text-indigo-700">
                    {log.action}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs text-slate-600">
                    {log.resource_id ?? "—"}
                  </td>
                  <td className="px-4 py-2.5 text-xs text-slate-600">{log.details ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </div>
      )}

      {tab === "ai_runs" && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-3">Run</th>
                <th className="px-4 py-3">Case</th>
                <th className="px-4 py-3">Agent</th>
                <th className="px-4 py-3">Summary</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {aiRuns.map((r) => (
                <tr key={r.run_id}>
                  <td className="px-4 py-2.5 font-mono text-xs">#{r.run_id}</td>
                  <td className="px-4 py-2.5 font-mono text-xs">Case #{r.case_id}</td>
                  <td className="px-4 py-2.5 font-semibold text-indigo-700">{r.agent_name}</td>
                  <td className="px-4 py-2.5 text-xs text-slate-600">{r.output_summary}</td>
                  <td className="px-4 py-2.5 text-xs font-semibold text-emerald-700">{r.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "onboarding" && (
        <div className="space-y-3">
          {onboardingRows.map((o) => (
            <div
              key={o.onboarding_id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
            >
              <div>
                <div className="font-semibold text-slate-900">
                  {o.applicant_name} ({o.enrollment_no})
                </div>
                <div className="text-xs text-slate-600">
                  Sponsor: {o.senior_name} ({o.senior_lawyer_id}) • OTP: {o.otp_status} • AI Doc:{" "}
                  {o.ai_verification_status} • Status: {o.approval_status} ({o.linked_status})
                </div>
              </div>
              {o.approval_status === "pending" && (
                <div className="flex gap-2">
                  <button
                    onClick={() => handleOnboardingDecision(o.onboarding_id, "approved")}
                    className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white"
                  >
                    Approve & Link
                  </button>
                  <button
                    onClick={() => handleOnboardingDecision(o.onboarding_id, "rejected")}
                    className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white"
                  >
                    Reject
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
