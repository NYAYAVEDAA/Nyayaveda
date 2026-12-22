import { Link } from "react-router-dom";
import { ArrowRight, CheckCircle2, FileSearch, GitBranch, Scale, ShieldCheck } from "lucide-react";

export default function HeroSection({ workspacePath = "/login" }) {
  return (
    <section
      id="home"
      className="relative overflow-hidden bg-[#101B35] text-white"
      aria-labelledby="hero-heading"
    >
      {/* Subtle architectural background frame */}
      <div className="pointer-events-none absolute inset-0">
        <img
          src="/images/indian-high-court.jpg"
          alt="Classical Indian High Court architectural facade"
          className="h-full w-full object-cover object-center opacity-20"
        />
        <div className="absolute inset-0 bg-gradient-to-b from-[#101B35]/90 via-[#101B35]/92 to-[#101B35]" />
      </div>

      <div className="relative mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:grid lg:grid-cols-12 lg:items-center lg:gap-12 lg:py-24">
        <div className="lg:col-span-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#C6A15B]/40 bg-[#C6A15B]/10 px-3.5 py-1.5 text-xs font-medium tracking-wide text-[#E7CD95]">
            <Scale className="h-3.5 w-3.5 text-[#C6A15B]" />
            <span>Indian Legal Assistance &amp; Case Preparation Platform</span>
          </div>

          <h1
            id="hero-heading"
            className="font-legal-serif mt-6 text-3xl font-semibold leading-tight tracking-tight text-white sm:text-5xl lg:text-[3.25rem]"
          >
            Making Legal Assistance Smarter, Simpler and More Accessible.
          </h1>

          <p className="mt-5 max-w-xl text-base leading-relaxed text-slate-300 sm:text-lg">
            Bringing intelligent legal assistance, AI-powered case preparation, and secure
            professional lawyer collaboration together in one platform.
          </p>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
            <Link
              to="/discover"
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-[#C6A15B] px-6 py-3 text-sm font-semibold text-[#101B35] shadow-sm transition hover:bg-[#d6b36f] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#C6A15B]"
            >
              Get Legal Help
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to={workspacePath}
              className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-500/70 bg-white/5 px-6 py-3 text-sm font-semibold text-white transition hover:border-[#C6A15B]/70 hover:bg-white/10 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
            >
              Explore Lawyer Workspace
            </Link>
          </div>

          <div className="mt-8 grid grid-cols-1 gap-3 border-t border-white/10 pt-6 text-xs text-slate-300 sm:grid-cols-3">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-[#C6A15B]" />
              <span>Public Consultation &amp; Discovery</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-[#C6A15B]" />
              <span>5 Coordinated Legal AI Agents</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-[#C6A15B]" />
              <span>Permission-Aware Case RAG</span>
            </div>
          </div>
        </div>

        {/* Hero Visual: Indian High Court frame + realistic software workspace preview */}
        <div className="mt-12 lg:col-span-6 lg:mt-0">
          <div className="relative rounded-2xl border border-white/15 bg-[#162447]/95 p-3 shadow-2xl">
            <div className="overflow-hidden rounded-xl border border-white/10 bg-[#F8F9FC] text-[#182033]">
              {/* Laptop / App Chrome */}
              <div className="flex items-center justify-between border-b border-slate-200 bg-[#101B35] px-4 py-2.5 text-xs text-slate-200">
                <div className="flex items-center gap-2">
                  <Scale className="h-3.5 w-3.5 text-[#C6A15B]" />
                  <span className="font-semibold tracking-wide">NYAYAVEDA WORKSPACE</span>
                  <span className="hidden rounded bg-white/10 px-2 py-0.5 text-[10px] text-[#E7CD95] sm:inline">
                    Illustrative Case Preview
                  </span>
                </div>
                <span className="text-[11px] text-slate-400">Role-Scoped • Audit Logged</span>
              </div>

              {/* Courthouse Strip */}
              <div className="relative h-24 overflow-hidden border-b border-slate-200 bg-[#101B35]">
                <img
                  src="/images/indian-high-court.jpg"
                  alt="Indian High Court architectural header"
                  className="h-full w-full object-cover object-center opacity-75"
                />
                <div className="absolute inset-0 bg-gradient-to-r from-[#101B35]/90 via-[#101B35]/50 to-transparent" />
                <div className="absolute bottom-2.5 left-4 right-4 flex items-end justify-between text-white">
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-[#E7CD95]">
                      Matter Dossier • BNS / BNSS / BSA 2023
                    </div>
                    <div className="font-legal-serif text-sm font-semibold sm:text-base">
                      Illustrative Commercial &amp; Bail Preparation Workspace
                    </div>
                  </div>
                </div>
              </div>

              {/* Software Interface Cards */}
              <div className="grid grid-cols-1 gap-3 p-4 sm:grid-cols-2">
                <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-xs">
                  <div className="flex items-center justify-between text-xs font-semibold text-[#101B35]">
                    <span className="flex items-center gap-1.5">
                      <FileSearch className="h-3.5 w-3.5 text-[#243F73]" />
                      Document Intelligence
                    </span>
                    <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
                      OCR + Extracted
                    </span>
                  </div>
                  <p className="mt-2 text-[11px] leading-relaxed text-[#687386]">
                    FIR, legal notices, and annexures indexed with page citations and language
                    detection across authorized case records.
                  </p>
                  <div className="mt-2.5 flex flex-wrap gap-1.5 text-[10px]">
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">Parties Mapped</span>
                    <span className="rounded bg-amber-50 px-2 py-0.5 text-amber-800">2 Date Checks</span>
                  </div>
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-xs">
                  <div className="flex items-center justify-between text-xs font-semibold text-[#101B35]">
                    <span className="flex items-center gap-1.5">
                      <GitBranch className="h-3.5 w-3.5 text-[#C6A15B]" />
                      Evidence Mapping
                    </span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-700">
                      Human Review
                    </span>
                  </div>
                  <div className="mt-2 space-y-1.5 text-[11px]">
                    <div className="flex items-center justify-between rounded bg-[#F8F9FC] px-2 py-1">
                      <span className="text-[#182033]">Bank Ledger Extract</span>
                      <span className="font-medium text-emerald-700">Supports Fact #1</span>
                    </div>
                    <div className="flex items-center justify-between rounded bg-[#F8F9FC] px-2 py-1">
                      <span className="text-[#182033]">Sec. 63 BSA Certificate</span>
                      <span className="font-medium text-amber-700">Review Needed</span>
                    </div>
                  </div>
                </div>

                <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-xs sm:col-span-2">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="flex items-center gap-1.5 font-semibold text-[#101B35]">
                      <ShieldCheck className="h-3.5 w-3.5 text-[#243F73]" />
                      Coordinated 5-Agent Legal Pipeline
                    </span>
                    <span className="text-[10px] font-medium text-[#687386]">
                      Human Approval Gate Active Before Drafting
                    </span>
                  </div>
                  <div className="mt-2.5 grid grid-cols-5 gap-1.5 text-center text-[10px] font-medium">
                    {[
                      "Understand",
                      "Evidence",
                      "Contradictions",
                      "Research",
                      "Drafting",
                    ].map((stage, idx) => (
                      <div
                        key={stage}
                        className={`rounded-md border px-1 py-1.5 ${
                          idx < 4
                            ? "border-[#243F73]/25 bg-[#243F73]/5 text-[#101B35]"
                            : "border-[#C6A15B] bg-[#C6A15B]/15 text-[#101B35]"
                        }`}
                      >
                        {stage}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
