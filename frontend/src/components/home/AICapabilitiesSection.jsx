import {
  AlertCircle,
  BookMarked,
  FileCheck2,
  FileSearch,
  GitMerge,
  LockKeyhole,
  PenTool,
  Users2,
} from "lucide-react";

const CAPABILITIES = [
  {
    icon: FileSearch,
    title: "Document Intelligence",
    description:
      "Extracts text from legal PDFs, DOCX, and scanned records with structural metadata, dates, parties, and Indian language detection.",
  },
  {
    icon: FileCheck2,
    title: "Case Understanding",
    description:
      "Distinguishes documented facts from allegations, builds chronological timelines, and frames triable legal issues with page citations.",
  },
  {
    icon: GitMerge,
    title: "Evidence Mapping",
    description:
      "Classifies documentary exhibits, links supporting records to case assertions, and surfaces items needing Sec. 63 BSA review.",
  },
  {
    icon: AlertCircle,
    title: "Contradiction Detection",
    description:
      "Cross-checks witness statements, dates, and monetary figures across documents to highlight conflicts and evidentiary gaps.",
  },
  {
    icon: BookMarked,
    title: "Legal Research Assistance",
    description:
      "Identifies relevant BNS, BNSS, BSA 2023 and historical IPC/CrPC/IEA context from curated Indian statutory rules and case records.",
  },
  {
    icon: PenTool,
    title: "AI-Assisted Legal Drafting",
    description:
      "Generates structured legal notices, bail applications, affidavits, and petitions with version diffs, validation, and DOCX/PDF export.",
  },
  {
    icon: LockKeyhole,
    title: "Permission-Aware RAG",
    description:
      "Filters vector and keyword retrieval strictly through case membership and document ACLs before any excerpt reaches an LLM.",
  },
  {
    icon: Users2,
    title: "Senior–Junior Collaboration",
    description:
      "Supports OTP-verified junior onboarding, delegated tasks, review approvals, and strict isolation of private Senior Lawyer notes.",
  },
];

export default function AICapabilitiesSection() {
  return (
    <section
      id="capabilities"
      className="bg-[#F8F9FC] py-16 sm:py-20"
      aria-labelledby="capabilities-heading"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C6A15B]">
            Platform Capabilities
          </p>
          <h2
            id="capabilities-heading"
            className="font-legal-serif mt-2 text-3xl font-semibold text-[#101B35] sm:text-4xl"
          >
            AI-Powered Legal Capabilities
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-[#687386] sm:text-base">
            Designed around legal accountability—traceable outputs, restricted retrieval, and
            human verification at every consequential step.
          </p>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {CAPABILITIES.map((cap) => {
            const Icon = cap.icon;
            return (
              <div
                key={cap.title}
                className="group rounded-xl border border-slate-200 bg-white p-6 transition duration-200 hover:-translate-y-0.5 hover:border-[#C6A15B]/70 hover:shadow-md"
              >
                <div className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-[#243F73]/10 text-[#243F73] transition group-hover:bg-[#101B35] group-hover:text-[#C6A15B]">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="font-legal-serif mt-4 text-lg font-semibold text-[#101B35]">
                  {cap.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-[#687386]">
                  {cap.description}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
