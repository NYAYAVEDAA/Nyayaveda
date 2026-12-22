import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  FileText,
  FolderGit2,
  Layers,
  RefreshCw,
  ShieldAlert,
  UserCheck,
} from "lucide-react";

const AGENTS = [
  {
    step: "01",
    name: "Case Understanding Agent",
    icon: FileText,
    bullets: [
      "Analyzes case documents",
      "Identifies important facts",
      "Understands case context",
      "Identifies relevant legal issues",
    ],
  },
  {
    step: "02",
    name: "Evidence Mapping Agent",
    icon: Layers,
    bullets: [
      "Connects evidence with relevant facts",
      "Organizes supporting materials",
      "Identifies evidence relationships",
    ],
  },
  {
    step: "03",
    name: "Gap and Contradiction Agent",
    icon: AlertTriangle,
    bullets: [
      "Identifies missing information",
      "Highlights contradictory statements",
      "Detects inconsistencies",
    ],
  },
  {
    step: "04",
    name: "Legal Research Agent",
    icon: BookOpen,
    bullets: [
      "Assists with legal research",
      "Identifies relevant legal provisions from available knowledge sources",
      "Supports precedent analysis",
    ],
  },
  {
    step: "05",
    name: "Legal Drafting Agent",
    icon: FolderGit2,
    bullets: [
      "Assists with structured legal document preparation",
      "Uses available case information",
      "Identifies missing drafting information",
      "Supports lawyer review and approval",
    ],
  },
];

export default function AIAgentsSection() {
  return (
    <section
      id="ai-agents"
      className="border-y border-slate-200 bg-white py-16 sm:py-20"
      aria-labelledby="agents-heading"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="mx-auto max-w-3xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C6A15B]">
            Coordinated Multi-Agent Architecture
          </p>
          <h2
            id="agents-heading"
            className="font-legal-serif mt-2 text-3xl font-semibold text-[#101B35] sm:text-4xl"
          >
            Five Specialized AI Agents. One Intelligent Legal Workflow.
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-[#687386] sm:text-base">
            Instead of five disconnected chatbots, a central orchestrator builds a dependency-aware
            execution plan grounded in authorized case documents and lawyer review gates.
          </p>
        </div>

        {/* 5 Specialized Agents */}
        <div className="mt-12 grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-5">
          {AGENTS.map((agent) => {
            const Icon = agent.icon;
            return (
              <div
                key={agent.name}
                className="flex flex-col rounded-xl border border-slate-200 bg-[#F8F9FC] p-5 transition hover:-translate-y-0.5 hover:border-[#243F73]/50 hover:shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <div className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-[#101B35] text-[#C6A15B]">
                    <Icon className="h-4 w-4" />
                  </div>
                  <span className="font-mono text-xs font-semibold text-[#687386]">
                    AGENT {agent.step}
                  </span>
                </div>
                <h3 className="font-legal-serif mt-4 text-lg font-semibold text-[#101B35]">
                  {agent.name}
                </h3>
                <ul className="mt-3 space-y-1.5 text-xs leading-relaxed text-[#687386]">
                  {agent.bullets.map((b) => (
                    <li key={b} className="flex items-start gap-1.5">
                      <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-[#C6A15B]" />
                      <span>{b}</span>
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>

        {/* Orchestration DAG Visualization */}
        <div className="mt-10 rounded-2xl border border-[#101B35]/15 bg-[#101B35] p-6 text-white sm:p-8">
          <div className="flex flex-col justify-between gap-4 border-b border-white/10 pb-5 sm:flex-row sm:items-center">
            <div>
              <h3 className="font-legal-serif text-xl font-semibold text-white">
                Central Agent Orchestration Pipeline
              </h3>
              <p className="mt-1 text-xs text-slate-300">
                Case Understanding → Evidence Mapping → Gap and Contradiction Analysis → Legal
                Research → Legal Drafting
              </p>
            </div>
            <span className="inline-flex w-fit items-center gap-1.5 rounded-full border border-[#C6A15B]/50 bg-[#C6A15B]/15 px-3 py-1 text-xs font-medium text-[#E7CD95]">
              <UserCheck className="h-3.5 w-3.5 text-[#C6A15B]" />
              Human Approval Before Drafting
            </span>
          </div>

          <div className="mt-6 grid grid-cols-1 items-center gap-4 lg:grid-cols-12">
            {/* Stage 1 */}
            <div className="rounded-xl border border-white/15 bg-white/5 p-4 lg:col-span-3">
              <div className="text-[10px] font-semibold uppercase tracking-wider text-[#E7CD95]">
                Stage 1 • Sequential Entry
              </div>
              <div className="mt-1 font-semibold text-white">Case Understanding</div>
              <p className="mt-1 text-xs text-slate-300">
                Builds shared case context from authorized RAG &amp; documents.
              </p>
            </div>

            <div className="hidden justify-center lg:col-span-1 lg:flex">
              <ArrowRight className="h-5 w-5 text-[#C6A15B]" />
            </div>

            {/* Stage 2 Parallel Branch */}
            <div className="rounded-xl border border-[#C6A15B]/35 bg-[#243F73]/40 p-4 lg:col-span-4">
              <div className="text-[10px] font-semibold uppercase tracking-wider text-[#E7CD95]">
                Stage 2 • Parallel Execution Branch
              </div>
              <div className="mt-2 space-y-2 text-xs">
                <div className="rounded-lg border border-white/10 bg-[#101B35]/70 px-3 py-2 font-medium text-white">
                  Evidence Mapping Agent
                </div>
                <div className="rounded-lg border border-white/10 bg-[#101B35]/70 px-3 py-2 font-medium text-white">
                  Gap &amp; Contradiction Agent
                </div>
                <div className="rounded-lg border border-white/10 bg-[#101B35]/70 px-3 py-2 font-medium text-white">
                  Legal Research Agent
                </div>
              </div>
            </div>

            <div className="hidden justify-center lg:col-span-1 lg:flex">
              <ArrowRight className="h-5 w-5 text-[#C6A15B]" />
            </div>

            {/* Stage 3 Approval + Drafting */}
            <div className="rounded-xl border border-[#C6A15B]/50 bg-[#C6A15B]/10 p-4 lg:col-span-3">
              <div className="text-[10px] font-semibold uppercase tracking-wider text-[#E7CD95]">
                Stage 3 • Approval Gate
              </div>
              <div className="mt-1 font-semibold text-white">Lawyer Review &amp; Drafting</div>
              <p className="mt-1 text-xs text-slate-300">
                Pauses at human approval gate (`waiting_for_approval`) prior to generating
                versioned drafts.
              </p>
            </div>
          </div>

          <div className="mt-6 grid grid-cols-1 gap-3 border-t border-white/10 pt-5 text-xs text-slate-300 sm:grid-cols-2 lg:grid-cols-4">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-[#C6A15B]" />
              <span>Dependency-driven DAG task planner</span>
            </div>
            <div className="flex items-center gap-2">
              <RefreshCw className="h-4 w-4 shrink-0 text-[#C6A15B]" />
              <span>Bounded retries, timeouts &amp; cancellation</span>
            </div>
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 shrink-0 text-[#C6A15B]" />
              <span>Output schema &amp; source validation</span>
            </div>
            <div className="flex items-center gap-2">
              <UserCheck className="h-4 w-4 shrink-0 text-[#C6A15B]" />
              <span>Advocate review preserves partial results</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
