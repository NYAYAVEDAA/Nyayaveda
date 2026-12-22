import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Briefcase, Plus, ArrowRight, Users, Building2 } from "lucide-react";
import { caseApi } from "../api/caseApi";
import { firmApi } from "../api/firmApi";
import { workflowApi } from "../api/workflowApi";

const STATUS_BADGE = {
  open: "bg-blue-50 text-blue-800 border border-blue-200",
  active: "bg-blue-50 text-blue-800 border border-blue-200",
  draft: "bg-slate-100 text-slate-700 border border-slate-200",
  intake: "bg-cyan-50 text-cyan-800 border border-cyan-200",
  awaiting_hearing: "bg-purple-50 text-purple-800 border border-purple-200",
  pending_judgment: "bg-amber-50 text-amber-800 border border-amber-200",
  in_progress: "bg-indigo-50 text-indigo-800 border border-indigo-200",
  review: "bg-amber-50 text-amber-800 border border-amber-200",
  disposed: "bg-teal-50 text-teal-800 border border-teal-200",
  closed: "bg-emerald-50 text-emerald-800 border border-emerald-200",
  archived: "bg-slate-100 text-slate-600 border border-slate-200",
};

export default function CasesPage() {
  const [cases, setCases] = useState([]);
  const [firms, setFirms] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [filters, setFilters] = useState({ status: "", priority: "", court: "", client_name: "" });
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(()=>new URLSearchParams(location.search).has("new"));
  const visible=cases.filter(c=>(!filters.status||filters.status===c.status)
      &&(!filters.priority||filters.priority===c.priority)
      &&(c.court_name||"").toLowerCase().includes(filters.court.trim().toLowerCase())
      &&(c.client_name||"").toLowerCase().includes(filters.client_name.trim().toLowerCase()));
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    firm_id: "",
    title: "",
    category: "Criminal Law",
    client_name: "",
    court_name: "",
    case_number: "",
    description: "",
  });

  const loadData = async () => {
    setLoading(true);
    setError("");
    try {

      const [caseList, firmList, dash] = await Promise.all([
        caseApi.list(),
        firmApi.getMyFirms(),
        workflowApi.getDashboard().catch(() => null),
      ]);
      setCases(caseList);
      setFirms(firmList);
      setDashboard(dash);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load cases.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await caseApi.create({
        firm_id: form.firm_id ? Number(form.firm_id) : null,
        title: form.title,
        category: form.category,
        client_name: form.client_name || null,
        court_name: form.court_name || null,
        case_number: form.case_number || null,
        description: form.description || null,
      });
      setForm({
        firm_id: "",
        title: "",
        category: "Criminal Law",
        client_name: "",
        court_name: "",
        case_number: "",
        description: "",
      });
      setShowForm(false);
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create case.");
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Case register</h1>
          <p className="mt-1 text-sm text-slate-600">
            Summary totals cover all accessible matters. Filter the register below.
          </p>
        </div>

        <button
          onClick={() => setShowForm(!showForm)}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800"
        >
          <Plus className="h-4 w-4" />
          {showForm ? "Close Form" : "New Legal Case"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      {dashboard && (
        <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-6">
            <div className="rounded-xl bg-slate-50 p-3 text-center">
              <div className="text-xl font-bold text-slate-900">{dashboard.total_cases}</div>
              <div className="text-xs text-slate-500">Total Cases</div>
            </div>
            <div className="rounded-xl bg-indigo-50 p-3 text-center">
              <div className="text-xl font-bold text-indigo-700">{dashboard.active_cases}</div>
              <div className="text-xs text-indigo-700">Active</div>
            </div>
            <div className="rounded-xl bg-amber-50 p-3 text-center">
              <div className="text-xl font-bold text-amber-700">{dashboard.pending_cases}</div>
              <div className="text-xs text-amber-700">Pending</div>
            </div>
            <div className="rounded-xl bg-emerald-50 p-3 text-center">
              <div className="text-xl font-bold text-emerald-700">{dashboard.closed_cases}</div>
              <div className="text-xs text-emerald-700">Closed/Disposed</div>
            </div>
            <div className="rounded-xl bg-purple-50 p-3 text-center">
              <div className="text-xl font-bold text-purple-700">{dashboard.upcoming_hearings_count}</div>
              <div className="text-xs text-purple-700">Upcoming Hearings</div>
            </div>
            <div className="rounded-xl bg-red-50 p-3 text-center">
              <div className="text-xl font-bold text-red-700">{dashboard.overdue_tasks_count}</div>
              <div className="text-xs text-red-700">Overdue Tasks</div>
            </div>
          </div>

          <div className="text-sm font-semibold" role="status">Showing {visible.length} of {cases.length} cases</div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-5">
            <select
              aria-label="Filter status" value={filters.status}
              onChange={(e) => setFilters({ ...filters, status: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All Statuses</option>
              <option value="active">Active</option>
              <option value="awaiting_hearing">Awaiting Hearing</option>
              <option value="open">Open</option>
              <option value="closed">Closed</option>{["review","archived","in_progress","disposed","draft","intake","pending_judgment"].map(v=><option key={v} value={v}>{v.replaceAll("_"," ")}</option>)}
            </select>
            <select
              aria-label="Filter priority" value={filters.priority}
              onChange={(e) => setFilters({ ...filters, priority: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All Priorities</option>
              <option value="urgent">Urgent</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
            <input
              placeholder="Filter Court..."
              aria-label="Filter court" value={filters.court}
              onChange={(e) => setFilters({ ...filters, court: e.target.value })}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <input
              placeholder="Filter Client..."
              aria-label="Filter client name" value={filters.client_name}
              onChange={(e) => setFilters({ ...filters, client_name: e.target.value })}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <button
              type="button"
              onClick={()=>setFilters({status:"",priority:"",court:"",client_name:""})}
              className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
            >
              Clear filters
            </button>
          </div>
        </div>
      )}

      {showForm && (
        <form
          onSubmit={handleCreate}
          className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <h2 className="text-lg font-semibold text-slate-900">Create New Case</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <input
              required
              minLength={3}
              placeholder="Case Title (e.g. Verma vs. State)"
              aria-label="Case title" value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
            />
            <select
              aria-label="Case category" value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="Criminal Law">Criminal Law</option>
              <option value="Property & Civil Law">Property & Civil Law</option>
              <option value="Family & Matrimonial Law">Family & Matrimonial Law</option>
              <option value="Corporate & Commercial Law">Corporate & Commercial Law</option>
              <option value="Constitutional & Writ">Constitutional & Writ</option>
              <option value="Labour & Employment Law">Labour & Employment Law</option>
              <option value="Consumer Protection">Consumer Protection</option>
            </select>
            <input
              placeholder="Client Name"
              aria-label="Case client name" value={form.client_name}
              onChange={(e) => setForm({ ...form, client_name: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="Court Name (e.g. High Court)"
              aria-label="Case court name" value={form.court_name}
              onChange={(e) => setForm({ ...form, court_name: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="Case / FIR Number"
              aria-label="Case case number" value={form.case_number}
              onChange={(e) => setForm({ ...form, case_number: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <select
              aria-label="Case firm id" value={form.firm_id}
              onChange={(e) => setForm({ ...form, firm_id: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Personal Case (No Firm)</option>
              {firms.map((f) => (
                <option key={f.firm_id} value={f.firm_id}>
                  Firm: {f.name}
                </option>
              ))}
            </select>
            <input
              placeholder="Brief case background / facts..."
              aria-label="Case description" value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
            />
          </div>

          <button
            type="submit"
            className="rounded-lg bg-slate-900 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Create Case Workspace
          </button>
        </form>
      )}

      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading accessible cases...
        </div>
      ) : cases.length && !visible.length ? (<p role="status">No cases match. Clear the filters to see all cases.</p>) : cases.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          No cases found. Click <strong>New Legal Case</strong> to open your first case workspace.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {visible.map((c) => (
            <div
              key={c.case_id}
              className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs text-slate-400">#{c.case_id}</span>
                      <span className="text-xs font-semibold uppercase text-indigo-700">
                        {c.category}
                      </span>
                    </div>
                    <h3 className="mt-0.5 text-lg font-bold text-slate-900">{c.title}</h3>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                      STATUS_BADGE[c.status] || "bg-slate-100 text-slate-700"
                    }`}
                  >
                    {c.status.replace("_", " ")}
                  </span>
                </div>

                <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-600">
                  {c.client_name && <span>Client: {c.client_name}</span>}
                  {c.court_name && <span>• {c.court_name}</span>}
                  {c.case_number && <span className="font-mono">• {c.case_number}</span>}
                </div>

                {c.description && (
                  <p className="mt-2 line-clamp-2 text-sm text-slate-600">{c.description}</p>
                )}
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                <div className="flex items-center gap-3 text-xs text-slate-500">
                  <span className="inline-flex items-center gap-1">
                    <Users className="h-3.5 w-3.5" />
                    {c.members.length} members
                  </span>
                  {c.firm_name && (
                    <span className="inline-flex items-center gap-1">
                      <Building2 className="h-3.5 w-3.5" />
                      {c.firm_name}
                    </span>
                  )}
                </div>

                <Link
                  to={`/cases/${c.case_id}`}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <Briefcase className="h-3.5 w-3.5" />
                  Open Workspace
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
