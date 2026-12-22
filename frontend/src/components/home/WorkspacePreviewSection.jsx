import { useState } from "react";
import {
  Bot,
  CalendarClock,
  CheckCircle2,
  FileText,
  FolderKanban,
  GitBranch,
  History,
  LayoutDashboard,
  MessageSquare,
  Scale,
  ScrollText,
} from "lucide-react";

const PREVIEW_TABS = [
  {
    key: "dashboard",
    label: "Dashboard",
    icon: LayoutDashboard,
    heading: "Centralized Case Operations Overview (Illustrative Sample)",
    stats: [
      { label: "Active Matters", value: "Sample: 14" },
      { label: "Upcoming Hearings", value: "Sample: 3 Confirmed" },
      { label: "Pending Draft Reviews", value: "Sample: 2 In Review" },
    ],
    rows: [
      { title: "Case Management & Deadlines", tag: "Filtered by Role ACL", tone: "bg-emerald-50 text-emerald-700" },
      { title: "Senior–Junior Task Progress", tag: "Approval Pending", tone: "bg-amber-50 text-amber-800" },
    ],
  },
  {
    key: "agents",
    label: "AI Agents & Mapping",
    icon: Bot,
    heading: "Orchestrated Case Intelligence & Evidence Mapping (Illustrative Sample)",
    stats: [
      { label: "Case Understanding", value: "12 Facts Extracted" },
      { label: "Evidence Mapping", value: "6 Exhibits Linked" },
      { label: "Contradictions", value: "2 Date Conflicts" },
    ],
    rows: [
      { title: "FIR Statement vs Bank Receipt Amount Variance", tag: "Flagged for Review", tone: "bg-amber-50 text-amber-800" },
      { title: "Sec. 482 BNSS & Sec. 138 NI Act Provisions", tag: "Local Curated Match", tone: "bg-indigo-50 text-indigo-700" },
    ],
  },
  {
    key: "drafting",
    label: "Drafting & Timeline",
    icon: ScrollText,
    heading: "Versioned Legal Drafting & Activity Timeline (Illustrative Sample)",
    stats: [
      { label: "Template Selected", value: "Bail Application" },
      { label: "Draft Version", value: "v2 (In Review)" },
      { label: "Export Ready", value: "Requires Approval" },
    ],
    rows: [
      { title: "DOCX & PDF Export Gate", tag: "Human Approval Required", tone: "bg-emerald-50 text-emerald-700" },
      { title: "Hearing & Deadline Timeline Events", tag: "Audit Logged", tone: "bg-slate-100 text-slate-700" },
    ],
  },
];

const WORKSPACE_MODULES = [
  { name: "Dashboard", icon: LayoutDashboard },
  { name: "Case Management", icon: FolderKanban },
  { name: "Documents", icon: FileText },
  { name: "AI Agents", icon: Bot },
  { name: "Evidence Mapping", icon: GitBranch },
  { name: "Legal Research", icon: Scale },
  { name: "Legal Drafting", icon: ScrollText },
  { name: "Consultations", icon: MessageSquare },
  { name: "Case Timeline", icon: History },
];

export default function WorkspacePreviewSection() {
  const [activeKey, setActiveKey] = useState("dashboard");
  const current = PREVIEW_TABS.find((t) => t.key === activeKey) || PREVIEW_TABS[0];

  return (
    <section
      className="bg-[#F8F9FC] py-16 sm:py-20"
      aria-labelledby="workspace-preview-heading"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C6A15B]">
            Product Preview
          </p>
          <h2
            id="workspace-preview-heading"
            className="font-legal-serif mt-2 text-3xl font-semibold text-[#101B35] sm:text-4xl"
          >
            Inside the Private Lawyer Workspace
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-[#687386] sm:text-base">
            Unified access to cases, documents, AI agents, evidence mapping, legal research,
            drafting, consultations, and activity timelines.
          </p>
        </div>

        <div className="mt-10 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-lg">
          {/* App Top Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-[#101B35] px-5 py-3 text-xs text-white">
            <div className="flex items-center gap-2 font-semibold">
              <Scale className="h-4 w-4 text-[#C6A15B]" />
              <span>NYAYAVEDA • Chambers Workspace Preview</span>
            </div>
            <span className="rounded-full border border-[#C6A15B]/50 bg-[#C6A15B]/15 px-3 py-0.5 text-[11px] font-medium text-[#E7CD95]">
              Illustrative Sample Interface — Not Actual Client Data
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12">
            {/* Sidebar Navigation Preview */}
            <aside className="border-b border-slate-200 bg-[#F8F9FC] p-4 lg:col-span-3 lg:border-r lg:border-b-0">
              <div className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-[#687386]">
                Workspace Modules
              </div>
              <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-3 lg:grid-cols-1">
                {WORKSPACE_MODULES.map((mod) => {
                  const Icon = mod.icon;
                  return (
                    <div
                      key={mod.name}
                      className="flex items-center gap-2 rounded-lg border border-slate-200/80 bg-white px-3 py-2 text-xs font-medium text-[#182033]"
                    >
                      <Icon className="h-3.5 w-3.5 shrink-0 text-[#243F73]" />
                      <span className="truncate">{mod.name}</span>
                    </div>
                  );
                })}
              </div>
            </aside>

            {/* Main Dashboard Content Preview */}
            <div className="p-5 sm:p-6 lg:col-span-9">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
                <div className="flex flex-wrap gap-2" role="tablist" aria-label="Workspace views">
                  {PREVIEW_TABS.map((tab) => {
                    const Icon = tab.icon;
                    const active = tab.key === activeKey;
                    return (
                      <button
                        key={tab.key}
                        type="button"
                        role="tab"
                        aria-selected={active}
                        onClick={() => setActiveKey(tab.key)}
                        className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                          active
                            ? "bg-[#101B35] text-white"
                            : "border border-slate-200 bg-[#F8F9FC] text-[#687386] hover:text-[#101B35]"
                        }`}
                      >
                        <Icon className="h-3.5 w-3.5" />
                        {tab.label}
                      </button>
                    );
                  })}
                </div>
                <span className="inline-flex items-center gap-1 text-xs text-[#687386]">
                  <CalendarClock className="h-3.5 w-3.5 text-[#C6A15B]" />
                  Illustrative Preview
                </span>
              </div>

              <h3 className="font-legal-serif mt-5 text-lg font-semibold text-[#101B35]">
                {current.heading}
              </h3>

              <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
                {current.stats.map((st) => (
                  <div
                    key={st.label}
                    className="rounded-xl border border-slate-200 bg-[#F8F9FC] p-4"
                  >
                    <div className="text-xs text-[#687386]">{st.label}</div>
                    <div className="mt-1 text-base font-semibold text-[#101B35]">
                      {st.value}
                    </div>
                  </div>
                ))}
              </div>

              <div className="mt-5 space-y-2.5">
                {current.rows.map((row) => (
                  <div
                    key={row.title}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm"
                  >
                    <div className="flex items-center gap-2 font-medium text-[#182033]">
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-[#243F73]" />
                      <span>{row.title}</span>
                    </div>
                    <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${row.tone}`}>
                      {row.tag}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
