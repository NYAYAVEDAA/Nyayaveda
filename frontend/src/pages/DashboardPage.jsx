import Practice from "./Practice";
import { Link } from "react-router-dom";
import {
  ShieldCheck,
  UserCheck,
  Search,
  Lock,
  Sparkles,
  CalendarCheck,
  Building2,
  Briefcase,
  Languages,
  UserPlus,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function DashboardPage() {
  const { user, isLawyer, isAdmin } = useAuth();

  if(isLawyer)return <Practice/>;
  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-indigo-700">
              NYAYAVEDA Workspace
            </p>
            <h1 className="mt-1 text-2xl font-bold text-slate-900">Welcome, {user.name}</h1>
            <p className="mt-1 text-sm text-slate-600">
              Signed in as{" "}
              <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-800">
                {user.role}
              </span>{" "}
              • Account status:{" "}
              <span className="font-semibold text-emerald-700">{user.status}</span>
            </p>
          </div>
          <Link
            to="/account"
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Account & Security
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Link
          to="/discover"
          className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-5 shadow-sm transition hover:border-indigo-400"
        >
          <Sparkles className="h-6 w-6 text-indigo-700" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">AI Lawyer Matching</h2>
          <p className="mt-1 text-sm text-slate-600">
            Describe a legal issue for AI domain classification and ranked verified lawyer matches.
          </p>
        </Link>

        <Link
          to="/consultations"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300"
        >
          <CalendarCheck className="h-6 w-6 text-blue-700" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">Consultations</h2>
          <p className="mt-1 text-sm text-slate-600">
            Request, accept, schedule, complete, and rate legal consultations end-to-end.
          </p>
        </Link>


        {(isLawyer || isAdmin) && (
          <>
            <Link
              to="/cases"
              className="rounded-xl border border-indigo-200 bg-white p-5 shadow-sm transition hover:border-indigo-400"
            >
              <Briefcase className="h-6 w-6 text-indigo-700" />
              <h2 className="mt-3 text-base font-semibold text-slate-900">
                Cases, RAG, Drafting &amp; Reports
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Manage cases, OCR, AI research, evidence, RAG notes, legal drafts, and DOCX/PDF reports.
              </p>
            </Link>

            <Link
              to="/firms"
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300"
            >
              <Building2 className="h-6 w-6 text-violet-700" />
              <h2 className="mt-3 text-base font-semibold text-slate-900">Firm &amp; Team Workspace</h2>
              <p className="mt-1 text-sm text-slate-600">
                Create law firms, manage advocate teams, and configure granular member permissions.
              </p>
            </Link>

            <Link
              to="/onboarding"
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300"
            >
              <UserPlus className="h-6 w-6 text-teal-700" />
              <h2 className="mt-3 text-base font-semibold text-slate-900">
                New Lawyer Onboarding
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Unlisted junior lawyer onboarding via AI doc check, Senior OTP, and firm linking.
              </p>
            </Link>
          </>
        )}

        <Link
          to="/multilingual"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300"
        >
          <Languages className="h-6 w-6 text-indigo-700" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">
            Multilingual Legal AI
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Detect Indian regional scripts and translate case summaries & notices safely.
          </p>
        </Link>

        <Link
          to="/lawyers/verified"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300"
        >
          <Search className="h-6 w-6 text-indigo-700" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">Verified Lawyer Directory</h2>
          <p className="mt-1 text-sm text-slate-600">
            Browse verified advocates filtered by specialization, location, and jurisdiction.
          </p>
        </Link>

        {isLawyer && (
          <Link
            to="/lawyer/verification"
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300"
          >
            <UserCheck className="h-6 w-6 text-emerald-700" />
            <h2 className="mt-3 text-base font-semibold text-slate-900">
              Professional Verification
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Complete your Bar Council profile, upload credentials, and track verification status.
            </p>
          </Link>
        )}

        {isAdmin && (
          <Link
            to="/admin"
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300"
          >
            <ShieldCheck className="h-6 w-6 text-amber-600" />
            <h2 className="mt-3 text-base font-semibold text-slate-900">Admin Governance Console</h2>
            <p className="mt-1 text-sm text-slate-600">
              Approve lawyer verifications, manage user roles/statuses, and inspect audit logs.
            </p>
          </Link>
        )}

        <Link
          to="/account"
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-indigo-300"
        >
          <Lock className="h-6 w-6 text-slate-700" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">Profile &amp; Security</h2>
          <p className="mt-1 text-sm text-slate-600">
            Update contact details, rotate your password, or manage account activation.
          </p>
        </Link>
      </div>

    </div>
  );
}
