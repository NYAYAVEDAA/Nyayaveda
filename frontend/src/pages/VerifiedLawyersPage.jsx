import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { BadgeCheck, MapPin, Briefcase, Search, CalendarPlus, Sparkles } from "lucide-react";
import { lawyerApi } from "../api/lawyerApi";
import ConsultationRequestModal from "../components/ConsultationRequestModal";

export default function VerifiedLawyersPage() {
  const navigate = useNavigate();
  const [lawyers, setLawyers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ q: "", specialization: "", location: "" });
  const [selectedLawyer, setSelectedLawyer] = useState(null);
  const [banner, setBanner] = useState("");

  const fetchLawyers = async (params = {}) => {
    setLoading(true);
    try {
      const cleaned = Object.fromEntries(
        Object.entries(params).filter(([, v]) => v && v.trim() !== "")
      );
      const data = await lawyerApi.listVerified(cleaned);
      setLawyers(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLawyers();
  }, []);

  const handleSearch = (e) => {
    e.preventDefault();
    fetchLawyers(filters);
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Verified Legal Professionals</h1>
          <p className="mt-1 text-sm text-slate-600">
            Every advocate listed here has passed Bar Council credential & document verification by
            the NYAYAVEDA administration.
          </p>
        </div>
        <button
          onClick={() => navigate("/discover")}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800"
        >
          <Sparkles className="h-4 w-4" />
          AI Problem Matcher
        </button>
      </div>

      {banner && (
        <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <span>{banner}</span>
          <button
            onClick={() => navigate("/consultations")}
            className="font-semibold text-emerald-900 underline"
          >
            View Consultations →
          </button>
        </div>
      )}

      <form
        onSubmit={handleSearch}
        className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-4"
      >
        <input
          placeholder="Search name, bar council..."
          value={filters.q}
          onChange={(e) => setFilters({ ...filters, q: e.target.value })}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
        />
        <input
          placeholder="Specialization (e.g. Criminal)"
          value={filters.specialization}
          onChange={(e) => setFilters({ ...filters, specialization: e.target.value })}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
        />
        <input
          placeholder="Location (e.g. Hyderabad)"
          value={filters.location}
          onChange={(e) => setFilters({ ...filters, location: e.target.value })}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
        />
        <button
          type="submit"
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800"
        >
          <Search className="h-4 w-4" />
          Search Verified
        </button>
      </form>

      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading verified lawyers...
        </div>
      ) : lawyers.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          No verified lawyers matched your criteria yet.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {lawyers.map((lawyer) => (
            <div
              key={lawyer.lawyer_id}
              className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-lg font-semibold text-slate-900">{lawyer.user_name}</h3>
                    <p className="text-xs font-medium uppercase tracking-wide text-indigo-700">
                      {lawyer.specialization}
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                    <BadgeCheck className="h-3.5 w-3.5" />
                    Verified
                  </span>
                </div>

                <div className="mt-4 space-y-1.5 text-sm text-slate-600">
                  <p className="flex items-center gap-2">
                    <Briefcase className="h-4 w-4 text-slate-400" />
                    {lawyer.bar_council} ({lawyer.enrollment_no})
                  </p>
                  <p className="flex items-center gap-2">
                    <MapPin className="h-4 w-4 text-slate-400" />
                    {lawyer.location} • {lawyer.jurisdiction}
                  </p>
                  <p className="text-xs text-slate-500">
                    {lawyer.experience_years} yrs • {lawyer.languages}
                  </p>
                </div>

                {lawyer.bio && (
                  <p className="mt-3 line-clamp-3 text-sm text-slate-600">{lawyer.bio}</p>
                )}
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                <span className="text-xs text-slate-400">
                  Verified {lawyer.verification_date || "—"}
                </span>
                <button
                  onClick={() => setSelectedLawyer(lawyer)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <CalendarPlus className="h-3.5 w-3.5" />
                  Book Consultation
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {selectedLawyer && (
        <ConsultationRequestModal
          lawyer={selectedLawyer}
          onClose={() => setSelectedLawyer(null)}
          onSuccess={() =>
            setBanner(`Consultation request sent to ${selectedLawyer.user_name}!`)
          }
        />
      )}
    </div>
  );
}
