const STEPS = [
  {
    number: "01",
    title: "Step 1 — Get Started",
    description:
      "Choose public legal assistance to match with verified advocates or sign into the private lawyer workspace.",
  },
  {
    number: "02",
    title: "Step 2 — Understand and Organize",
    description:
      "Use intelligent tools to organize legal information, upload and OCR documents, and understand relevant case details.",
  },
  {
    number: "03",
    title: "Step 3 — Take the Next Step",
    description:
      "Connect with a qualified lawyer through consultations or continue structured case preparation, research, and drafting.",
  },
];

export default function HowItWorksSection() {
  return (
    <section
      id="how-it-works"
      className="border-t border-slate-200 bg-white py-16 sm:py-20"
      aria-labelledby="how-heading"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C6A15B]">
            Structured Workflow
          </p>
          <h2
            id="how-heading"
            className="font-legal-serif mt-2 text-3xl font-semibold text-[#101B35] sm:text-4xl"
          >
            How NYAYAVEDA Works
          </h2>
        </div>

        {/* Horizontal timeline on desktop, vertical timeline on mobile */}
        <div className="relative mt-12">
          <div
            aria-hidden="true"
            className="absolute left-6 top-6 bottom-6 w-0.5 bg-slate-200 md:left-16 md:right-16 md:top-6 md:bottom-auto md:h-0.5 md:w-auto"
          />

          <div className="grid grid-cols-1 gap-8 md:grid-cols-3 md:gap-6">
            {STEPS.map((step) => (
              <div key={step.number} className="relative flex gap-5 md:block md:text-center">
                <div className="relative z-10 flex h-12 w-12 shrink-0 items-center justify-center rounded-full border-2 border-[#C6A15B] bg-[#101B35] font-mono text-sm font-bold text-[#C6A15B] shadow-sm md:mx-auto">
                  {step.number}
                </div>
                <div className="rounded-xl border border-slate-200 bg-[#F8F9FC] p-6 md:mt-5 md:text-left">
                  <h3 className="font-legal-serif text-lg font-semibold text-[#101B35]">
                    {step.title}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-[#687386]">
                    {step.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
