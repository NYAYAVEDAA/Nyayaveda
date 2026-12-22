import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { X, CalendarCheck } from "lucide-react";
import { consultationApi } from "../api/consultationApi";
import { useAuth } from "../context/AuthContext";

export default function ConsultationRequestModal({
  lawyer,
  initialDomain = "",
  initialDetails = "",
  onClose,
  onSuccess,
}) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("online");
  const [consultationDate, setConsultationDate] = useState("");
  const [details, setDetails] = useState(initialDetails);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (!lawyer) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!user) {
      navigate("/login");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      await consultationApi.create({
        lawyer_id: lawyer.lawyer_id,
        mode,
        consultation_date: consultationDate ? new Date(consultationDate).toISOString() : null,
        detected_domain: initialDomain || lawyer.specialization,
        details,
      });
      onSuccess?.();
      onClose();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not submit consultation request.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Request Legal Consultation</h2>
            <p className="text-sm text-slate-600">
              With <span className="font-semibold text-indigo-700">{lawyer.user_name}</span> (
              {lawyer.specialization})
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {!user && (
          <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
            Please sign in to submit a consultation request.
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-slate-700">Consultation Mode</label>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="online">Online (Video / Call)</option>
                <option value="in_person">In-Person (Chamber / Office)</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700">
                Preferred Date & Time (Optional)
              </label>
              <input
                type="datetime-local"
                value={consultationDate}
                onChange={(e) => setConsultationDate(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700">
              Legal Matter Summary (min 10 chars)
            </label>
            <textarea
              required
              minLength={10}
              rows={4}
              value={details}
              onChange={(e) => setDetails(e.target.value)}
              placeholder="Briefly describe your case facts, dates, and what legal help you need..."
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
            >
              <CalendarCheck className="h-4 w-4" />
              {submitting ? "Sending..." : user ? "Send Request" : "Sign in to Request"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
