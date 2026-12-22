import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Sparkles, BadgeCheck, MapPin, Briefcase, Languages, CalendarPlus } from "lucide-react";
import { discoveryApi } from "../api/discoveryApi";
import ConsultationRequestModal from "../components/ConsultationRequestModal";

const SAMPLE_PROBLEMS = [
  {
    label: "Criminal / Anticipatory Bail",
    text: "An FIR has been filed against my brother for alleged cheating and we urgently need anticipatory bail representation in High Court.",
  },
  {
    label: "Property & Tenant Dispute",
    text: "My landlord is threatening illegal eviction without notice and refusing to return our security deposit on a residential lease.",
  },
  {
    label: "Startup & Commercial Contract",
    text: "Our SaaS startup needs help drafting a founder shareholder agreement, NDA, and reviewing an enterprise client breach of contract.",
  },
];

export default function LawyerDiscoveryPage() {
  const navigate = useNavigate();
  const [form, setForm] = useState({
    problem_description: "",
    location: "",
    jurisdiction: "",
    language: "",
    consultation_mode: "any",
  });
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selectedLawyer, setSelectedLawyer] = useState(null);
  const [banner, setBanner] = useState("");

  const handleDiscover = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setBanner("");
    try {
      const payload = {
        problem_description: form.problem_description,
        location: form.location || null,
        jurisdiction: form.jurisdiction || null,
        language: form.language || null,
        consultation_mode: form.consultation_mode,
      };
      const data = await discoveryApi.matchLawyers(payload);
      setResult(data);
    } catch (err) {
      setError(err.response?.data?.detail || "AI lawyer matching failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="rounded-2xl bg-gradient-to-r from-indigo-900 to-slate-900 p-6 text-white shadow-sm">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-200">
          <Sparkles className="h-4 w-4" />
          AI Legal Intake &amp; Verified Lawyer Matching
        </div>
        <h1 className="mt-1 text-2xl font-bold">Describe Your Legal Problem</h1>
        <p className="mt-1 max-w-2xl text-sm text-indigo-100">
          NYAYAVEDA classifies your issue into the appropriate Indian legal domain and ranks
          Bar-Council-verified lawyers by specialization, location, language, and experience.
        </p>
      </div>

      {banner && (
        <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <span>{banner}</span>
          <button
            onClick={() => navigate("/consultations")}
            className="font-semibold text-emerald-900 underline"
          >
            View My Consultations →
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <form
        onSubmit={handleDiscover}
        className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-slate-500">Quick test scenarios:</span>
          {SAMPLE_PROBLEMS.map((sample) => (
            <button
              key={sample.label}
              type="button"
              onClick={() => setForm({ ...form, problem_description: sample.text })}
              className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
            >
              {sample.label}
            </button>
          ))}
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700">
            Describe your situation (min 10 characters)
          </label>
          <textarea
            required
            minLength={10}
            rows={4}
            value={form.problem_description}
            onChange={(e) => setForm({ ...form, problem_description: e.target.value })}
            placeholder="Explain what happened, relevant dates, court/police notices, or contract issues..."
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-indigo-600 focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
          <div>
            <label className="block text-xs font-medium text-slate-600">Preferred City</label>
            <input
              value={form.location}
              onChange={(e) => setForm({ ...form, location: e.target.value })}
              placeholder="e.g. Hyderabad"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600">Court / Jurisdiction</label>
            <input
              value={form.jurisdiction}
              onChange={(e) => setForm({ ...form, jurisdiction: e.target.value })}
              placeholder="e.g. High Court"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600">Language</label>
            <input
              value={form.language}
              onChange={(e) => setForm({ ...form, language: e.target.value })}
              placeholder="e.g. English, Telugu"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600">Consultation Mode</label>
            <select
              value={form.consultation_mode}
              onChange={(e) => setForm({ ...form, consultation_mode: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="any">Any Mode</option>
              <option value="online">Online</option>
              <option value="in_person">In-Person</option>
            </select>
          </div>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
        >
          <Sparkles className="h-4 w-4" />
          {loading ? "Analyzing & Matching..." : "Classify & Find Verified Lawyers"}
        </button>
      </form>

      {result && (
        <div className="space-y-6">
          <div className="rounded-2xl border border-indigo-200 bg-indigo-50/70 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold uppercase tracking-wide text-indigo-700">
                  AI Classification
                </span>
                <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold text-indigo-800 shadow-xs">
                  {result.classification.primary_domain}
                </span>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                    result.classification.urgency === "high"
                      ? "bg-red-100 text-red-700"
                      : "bg-amber-100 text-amber-800"
                  }`}
                >
                  {result.classification.urgency} urgency
                </span>
              </div>
              <span className="font-mono text-xs text-slate-500">
                Engine: {result.classification.classifier_source} • Evaluated{" "}
                {result.total_verified_evaluated} verified lawyers
              </span>
            </div>
            <p className="mt-2 text-sm text-slate-700">{result.classification.summary}</p>
            {result.classification.extracted_keywords.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {result.classification.extracted_keywords.map((kw) => (
                  <span
                    key={kw}
                    className="rounded bg-white px-2 py-0.5 font-mono text-xs text-slate-600"
                  >
                    #{kw}
                  </span>
                ))}
              </div>
            )}
          </div>

          {result.matches.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
              No verified lawyers are available yet. Ask an Admin to verify registered lawyers in
              the Admin Console.
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {result.matches.map(({ lawyer, match_score, match_reasons }) => (
                <div
                  key={lawyer.lawyer_id}
                  className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
                >
                  <div>
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h3 className="text-lg font-semibold text-slate-900">{lawyer.user_name}</h3>
                        <p className="text-xs font-semibold uppercase text-indigo-700">
                          {lawyer.specialization}
                        </p>
                      </div>
                      <div className="text-right">
                        <span className="inline-block rounded-full bg-indigo-700 px-3 py-1 text-xs font-bold text-white">
                          {match_score}% Match
                        </span>
                        <div className="mt-1 flex items-center justify-end gap-1 text-xs font-medium text-emerald-700">
                          <BadgeCheck className="h-3.5 w-3.5" />
                          Verified
                        </div>
                      </div>
                    </div>

                    <div className="mt-3 space-y-1 text-sm text-slate-600">
                      <p className="flex items-center gap-2">
                        <Briefcase className="h-4 w-4 text-slate-400" />
                        {lawyer.bar_council} ({lawyer.enrollment_no}) • {lawyer.experience_years} yrs
                      </p>
                      <p className="flex items-center gap-2">
                        <MapPin className="h-4 w-4 text-slate-400" />
                        {lawyer.location} • {lawyer.jurisdiction}
                      </p>
                      <p className="flex items-center gap-2">
                        <Languages className="h-4 w-4 text-slate-400" />
                        {lawyer.languages}
                      </p>
                    </div>

                    {match_reasons.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {match_reasons.map((reason) => (
                          <span
                            key={reason}
                            className="rounded-md bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-800"
                          >
                            ✓ {reason}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                    <span className="text-xs text-slate-500">
                      Modes: {lawyer.consultation_modes.replace("_", "-")}
                    </span>
                    <button
                      onClick={() => setSelectedLawyer(lawyer)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      <CalendarPlus className="h-4 w-4" />
                      Request Consultation
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {selectedLawyer && (
        <ConsultationRequestModal
          lawyer={selectedLawyer}
          initialDomain={result?.classification?.primary_domain || ""}
          initialDetails={form.problem_description}
          onClose={() => setSelectedLawyer(null)}
          onSuccess={() =>
            setBanner(`Consultation request sent to ${selectedLawyer.user_name}!`)
          }
        />
      )}
    </div>
  );
}
