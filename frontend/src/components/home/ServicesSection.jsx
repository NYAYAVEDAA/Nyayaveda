import { Link } from "react-router-dom";
import { ArrowRight, Briefcase, Check, Users } from "lucide-react";

export default function ServicesSection({ workspacePath = "/login" }) {
  return (
    <section
      id="individuals"
      className="bg-[#F8F9FC] py-16 sm:py-20"
      aria-labelledby="services-heading"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C6A15B]">
            Dual Legal Experience
          </p>
          <h2
            id="services-heading"
            className="font-legal-serif mt-2 text-3xl font-semibold text-[#101B35] sm:text-4xl"
          >
            Built for Citizens Seeking Clarity and Lawyers Preparing Cases
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-[#687386] sm:text-base">
            One platform bridging accessible public legal guidance and rigorous advocate workflows
            without mixing public queries with confidential chambers data.
          </p>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-8 lg:grid-cols-2">
          {/* For Individuals */}
          <div className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-8 shadow-sm transition hover:shadow-md">
            <div>
              <div className="inline-flex items-center gap-2 rounded-full bg-[#243F73]/10 px-3 py-1 text-xs font-semibold text-[#243F73]">
                <Users className="h-3.5 w-3.5" />
                For Individuals
              </div>
              <h3 className="font-legal-serif mt-5 text-2xl font-semibold text-[#101B35] sm:text-3xl">
                Legal Support Starts with Clarity.
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-[#687386] sm:text-base">
                Understand your legal concerns, explore relevant information, discover verified
                lawyers, and request professional consultations.
              </p>

              <ul className="mt-6 space-y-2.5 text-sm text-[#182033]">
                {[
                  "Describe your legal problem for initial domain and urgency classification",
                  "Discover admin-verified lawyers filtered by domain, location, and language",
                  "Inspect lawyer credentials and book available consultation slots",
                  "Communicate securely and share documents inside accepted consultations",
                ].map((pt) => (
                  <li key={pt} className="flex items-start gap-2.5">
                    <Check className="mt-0.5 h-4 w-4 shrink-0 text-[#243F73]" />
                    <span>{pt}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-8 border-t border-slate-100 pt-6">
              <Link
                to="/discover"
                className="inline-flex items-center gap-2 rounded-lg bg-[#243F73] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#101B35]"
              >
                Find Legal Assistance
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>

          {/* For Lawyers */}
          <div
            id="lawyers"
            className="flex flex-col justify-between rounded-2xl border border-[#101B35] bg-[#101B35] p-8 text-white shadow-sm transition hover:shadow-md"
          >
            <div>
              <div className="inline-flex items-center gap-2 rounded-full border border-[#C6A15B]/40 bg-[#C6A15B]/15 px-3 py-1 text-xs font-semibold text-[#E7CD95]">
                <Briefcase className="h-3.5 w-3.5 text-[#C6A15B]" />
                For Lawyers &amp; Law Firms
              </div>
              <h3 className="font-legal-serif mt-5 text-2xl font-semibold text-white sm:text-3xl">
                Prepare Cases with Greater Intelligence.
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-slate-300 sm:text-base">
                Organize case documents, identify important facts, analyze evidence, research legal
                issues, and prepare drafts with AI-assisted tools.
              </p>

              <ul className="mt-6 space-y-2.5 text-sm text-slate-200">
                {[
                  "Case lifecycle, hearings, statutory deadlines, tasks, and activity timelines",
                  "Document uploads, OCR extraction, and permission-aware hybrid RAG search",
                  "Coordinated 5-agent analysis, contradiction checks, and structured legal drafting",
                  "Senior–Junior advocate collaboration, OTP onboarding, and restricted notes",
                ].map((pt) => (
                  <li key={pt} className="flex items-start gap-2.5">
                    <Check className="mt-0.5 h-4 w-4 shrink-0 text-[#C6A15B]" />
                    <span>{pt}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-8 border-t border-white/10 pt-6">
              <Link
                to={workspacePath}
                className="inline-flex items-center gap-2 rounded-lg bg-[#C6A15B] px-5 py-2.5 text-sm font-semibold text-[#101B35] transition hover:bg-[#d6b36f]"
              >
                Explore Lawyer Workspace
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
