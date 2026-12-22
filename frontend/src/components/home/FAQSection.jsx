import { useState } from "react";
import { ChevronDown } from "lucide-react";

const FAQS = [
  {
    q: "What is NYAYAVEDA?",
    a: "NYAYAVEDA is an Indian legal technology platform combining a public legal assistance portal (problem classification, verified lawyer discovery, and consultations) with a private lawyer workspace for case management, OCR, five coordinated AI agents, legal drafting, and Senior–Junior collaboration.",
  },
  {
    q: "Who can use the platform?",
    a: "The platform supports Public Users seeking legal assistance as well as verified legal professionals across Advocate, Senior Lawyer, Junior Advocate, and Administrator roles.",
  },
  {
    q: "How can individuals find lawyers?",
    a: "Individuals can visit the public Lawyer Discovery page, describe their legal concern, filter by practice domain, location, language, and consultation mode, inspect verified advocate profiles, and request an available consultation slot.",
  },
  {
    q: "What are the five AI agents?",
    a: "The five registered agents are Case Understanding Agent, Evidence Mapping Agent, Gap and Contradiction Agent, Legal Research Agent, and Legal Drafting Agent—coordinated by a central orchestrator with task dependencies, validation checks, and human review.",
  },
  {
    q: "Can lawyers manage their cases?",
    a: "Yes. Advocates and firm teams can create cases, track status history, schedule court hearings and deadlines, assign team tasks, manage client profiles, upload encrypted case documents, and maintain unified activity timelines.",
  },
  {
    q: "How does permission-aware document access work?",
    a: "Before any document is downloaded or passed to RAG or AI agents, the backend verifies active case membership and per-document user ACLs. Restricted Senior Lawyer notes and blocked case documents are excluded from unauthorized team members and AI retrieval.",
  },
  {
    q: "Does AI replace a qualified advocate?",
    a: "No. AI outputs, summaries, research, and first-draft legal documents are assistive preparation tools. Mandatory lawyer review and human approval gates remain with qualified advocates.",
  },
  {
    q: "Are legal citations independently verified?",
    a: "External live legal databases (such as Indian Kanoon, SCC Online, Manupatra, or eCourts) are not integrated. Legal Research uses curated local Indian statutory/precedent knowledge alongside authorized case documents, while automated validation guards flag uncorroborated LLM-generated or historical citations for advocate verification.",
  },
];

export default function FAQSection() {
  const [openIdx, setOpenIdx] = useState(0);

  return (
    <section
      id="faq"
      className="bg-[#F8F9FC] py-16 sm:py-20"
      aria-labelledby="faq-heading"
    >
      <div className="mx-auto max-w-4xl px-4 sm:px-6">
        <div className="text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C6A15B]">
            Questions &amp; Answers
          </p>
          <h2
            id="faq-heading"
            className="font-legal-serif mt-2 text-3xl font-semibold text-[#101B35] sm:text-4xl"
          >
            Frequently Asked Questions
          </h2>
        </div>

        <div className="mt-10 divide-y divide-slate-200 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          {FAQS.map((item, idx) => {
            const isOpen = openIdx === idx;
            const panelId = `faq-panel-${idx}`;
            const btnId = `faq-btn-${idx}`;
            return (
              <div key={item.q}>
                <h3>
                  <button
                    id={btnId}
                    type="button"
                    aria-expanded={isOpen}
                    aria-controls={panelId}
                    onClick={() => setOpenIdx(isOpen ? -1 : idx)}
                    className="flex w-full items-center justify-between gap-4 px-6 py-4 text-left text-sm font-semibold text-[#101B35] transition hover:bg-[#F8F9FC] sm:text-base"
                  >
                    <span>{item.q}</span>
                    <ChevronDown
                      className={`h-4 w-4 shrink-0 text-[#243F73] transition-transform duration-200 ${
                        isOpen ? "rotate-180" : ""
                      }`}
                    />
                  </button>
                </h3>
                <div
                  id={panelId}
                  role="region"
                  aria-labelledby={btnId}
                  hidden={!isOpen}
                  className="px-6 pb-5 text-sm leading-relaxed text-[#687386]"
                >
                  {item.a}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
