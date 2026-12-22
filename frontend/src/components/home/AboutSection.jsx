import { Scale } from "lucide-react";

export default function AboutSection() {
  return (
    <section
      id="about"
      className="border-b border-slate-200 bg-white py-16 sm:py-20"
      aria-labelledby="about-heading"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
          <div className="lg:col-span-6">
            <div className="overflow-hidden rounded-2xl border border-slate-200 bg-[#101B35] shadow-md">
              <img
                src="/images/indian-legal-chambers.jpg"
                alt="Indian Senior Advocate legal chambers and law library"
                className="h-72 w-full object-cover object-center sm:h-96"
              />
            </div>
          </div>

          <div className="lg:col-span-6">
            <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-[#C6A15B]">
              <Scale className="h-4 w-4" />
              About NYAYAVEDA
            </div>
            <h2
              id="about-heading"
              className="font-legal-serif mt-3 text-3xl font-semibold text-[#101B35] sm:text-4xl"
            >
              Technology Supporting Better Legal Work.
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-[#687386] sm:text-base">
              NYAYAVEDA aims to make legal assistance more accessible while helping legal
              professionals organize, understand, research, and prepare cases more efficiently
              through intelligent tools and structured workflows.
            </p>
            <p className="mt-4 text-sm leading-relaxed text-[#687386] sm:text-base">
              Built for Indian legal practice across criminal, civil, commercial, property, and
              matrimonial workflows, the platform keeps qualified human advocates in control of
              client advice, evidence evaluation, and document approval.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
