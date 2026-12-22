import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";

export default function CTASection({ workspacePath = "/login" }) {
  return (
    <section
      className="bg-[#101B35] py-16 text-white sm:py-20"
      aria-labelledby="final-cta-heading"
    >
      <div className="mx-auto max-w-4xl px-4 text-center sm:px-6">
        <div className="mx-auto h-0.5 w-16 bg-[#C6A15B]" />
        <h2
          id="final-cta-heading"
          className="font-legal-serif mt-6 text-3xl font-semibold text-white sm:text-4xl"
        >
          Move Forward with Greater Legal Clarity.
        </h2>
        <p className="mx-auto mt-4 max-w-2xl text-sm leading-relaxed text-slate-300 sm:text-base">
          Whether you need legal assistance or smarter case preparation, NYAYAVEDA brings
          intelligent tools and professional legal collaboration together.
        </p>

        <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
          <Link
            to="/discover"
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-[#C6A15B] px-6 py-3 text-sm font-semibold text-[#101B35] transition hover:bg-[#d6b36f]"
          >
            Get Legal Help
            <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            to={workspacePath}
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-white/25 bg-white/5 px-6 py-3 text-sm font-semibold text-white transition hover:border-[#C6A15B]/70 hover:bg-white/10"
          >
            Access Lawyer Workspace
          </Link>
        </div>
      </div>
    </section>
  );
}
