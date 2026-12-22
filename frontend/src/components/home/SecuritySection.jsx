import {
  FileLock2,
  Fingerprint,
  KeyRound,
  ScrollText,
  ShieldCheck,
  UserCog,
} from "lucide-react";

const SECURITY_CONTROLS = [
  {
    icon: UserCog,
    title: "Role-Based Access Control",
    description:
      "Backend enforcement across Public Users, Advocates, Senior Lawyers, Junior Advocates, and Administrators prevents privilege escalation.",
  },
  {
    icon: FileLock2,
    title: "Permission-Aware Document Access",
    description:
      "Every document download, view, and RAG chunk retrieval is filtered strictly by active case assignment and per-user document ACLs.",
  },
  {
    icon: KeyRound,
    title: "Secure Authentication",
    description:
      "HttpOnly cookie sessions, CSRF double-submit verification, refresh-token rotation with replay detection, and session revocation.",
  },
  {
    icon: ShieldCheck,
    title: "Protected Legal Documents",
    description:
      "Server-side path isolation, magic-byte file checks, and at-rest field/file encryption with administrative key rotation support.",
  },
  {
    icon: Fingerprint,
    title: "Senior–Junior Access Control",
    description:
      "Junior advocate onboarding uses HMAC-hashed single-use OTPs sent to the supervising Senior Lawyer, while private Senior notes remain isolated.",
  },
  {
    icon: ScrollText,
    title: "Audit Logging",
    description:
      "Security-relevant actions—sign-ins, OTP checks, document access, AI runs, and admin decisions—are recorded with sanitized audit logs.",
  },
];

export default function SecuritySection() {
  return (
    <section
      id="security"
      className="bg-[#101B35] py-16 text-white sm:py-20"
      aria-labelledby="security-heading"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-12 lg:items-start">
          <div className="lg:col-span-4">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#C6A15B]">
              Confidentiality Architecture
            </p>
            <h2
              id="security-heading"
              className="font-legal-serif mt-2 text-3xl font-semibold text-white sm:text-4xl"
            >
              Your Legal Information Deserves Protection.
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-slate-300 sm:text-base">
              Legal practice depends on client privilege and strict matter separation. NYAYAVEDA
              applies backend authorization before any document is downloaded or passed into AI
              context, reducing accidental cross-case or cross-firm exposure.
            </p>
            <p className="mt-4 rounded-lg border border-white/15 bg-white/5 p-3.5 text-xs leading-relaxed text-slate-300">
              Note: Privacy notices, consent logs, and data request workflows support internal
              DPDP Act 2023 readiness and require independent legal review for formal regulatory
              certification.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:col-span-8">
            {SECURITY_CONTROLS.map((ctrl) => {
              const Icon = ctrl.icon;
              return (
                <div
                  key={ctrl.title}
                  className="rounded-xl border border-white/10 bg-white/5 p-5 transition hover:border-[#C6A15B]/50"
                >
                  <div className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-[#C6A15B]/15 text-[#C6A15B]">
                    <Icon className="h-4 w-4" />
                  </div>
                  <h3 className="font-legal-serif mt-3 text-lg font-semibold text-white">
                    {ctrl.title}
                  </h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-300 sm:text-sm">
                    {ctrl.description}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
