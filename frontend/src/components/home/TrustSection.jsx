import { Briefcase, Lock, Scale } from "lucide-react";

const TRUST_PILLARS = [
  {
    icon: Scale,
    title: "Intelligent Legal Assistance",
    description:
      "Helps citizens articulate legal concerns in plain language, view relevant statutory context, and connect with verified advocates.",
  },
  {
    icon: Briefcase,
    title: "Smarter Case Preparation",
    description:
      "Transforms uploaded FIRs, contracts, affidavits, and notices into structured chronologies, evidence matrices, and traceable drafts.",
  },
  {
    icon: Lock,
    title: "Secure Professional Collaboration",
    description:
      "Enforces role-based permissions, Senior–Junior OTP onboarding, restricted document ACLs, and auditable case team workflows.",
  },
];

export default function TrustSection() {
  return (
    <section
      className="border-b border-slate-200 bg-white py-14"
      aria-labelledby="trust-heading"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="sr-only">
          <h2 id="trust-heading">Core Platform Values</h2>
        </div>
        <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
          {TRUST_PILLARS.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className="rounded-xl border border-slate-200 bg-[#F8F9FC] p-6 transition hover:border-[#C6A15B]/60 hover:shadow-sm"
              >
                <div className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-[#101B35] text-[#C6A15B]">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="font-legal-serif mt-4 text-xl font-semibold text-[#101B35]">
                  {item.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-[#687386]">
                  {item.description}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
