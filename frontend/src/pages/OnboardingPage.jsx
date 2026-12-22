import { useEffect, useState } from "react";
import { UserCheck, Upload, KeyRound, Link2, CheckCircle2, XCircle } from "lucide-react";
import { onboardingApi } from "../api/multilingualOnboardingApi";
import { useAuth } from "../context/AuthContext";

export default function OnboardingPage() {
  const { user } = useAuth();
  const isSeniorCapable = ["senior", "advocate", "admin"].includes(user.role);
  const isApplicantCapable = ["junior", "advocate"].includes(user.role);

  const [tab, setTab] = useState(user.role === "senior" ? "senior" : "applicant");
  const [myRequests, setMyRequests] = useState([]);
  const [seniorRequests, setSeniorRequests] = useState([]);
  const [form, setForm] = useState({
    enrollment_no: "",
    bar_council: "Bar Council of Telangana",
    specialization: "Criminal Law",
    location: "Hyderabad",
    senior_identifier: "",
  });
  const [docFiles, setDocFiles] = useState({});
  const [otpInputs, setOtpInputs] = useState({});
  const [banner, setBanner] = useState("");
  const [error, setError] = useState("");

  const loadData = async () => {
    setError("");
    try {
      if (isApplicantCapable) {
        setMyRequests(await onboardingApi.getMyRequests());
      }
      if (isSeniorCapable) {
        setSeniorRequests(await onboardingApi.getSeniorRequests());
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load onboarding records.");
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleSubmitRequest = async (e) => {
    e.preventDefault();
    setError("");
    setBanner("");
    try {
      const created = await onboardingApi.submitRequest(form);
      setBanner(
        `Onboarding #${created.onboarding_id} submitted. A single-use verification OTP has been dispatched exclusively to your Senior Lawyer (${created.senior_name || created.senior_lawyer_id}).`
      );
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Onboarding request failed.");
    }
  };

  const handleUploadDoc = async (onboardingId) => {
    const file = docFiles[onboardingId];
    if (!file) return;
    setError("");
    setBanner("");
    try {
      const updated = await onboardingApi.uploadDocument(onboardingId, file);
      setBanner(
        `Uploaded credential for #${onboardingId}: AI status is ${updated.ai_verification_status}.`
      );
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "Document upload failed.");
    }
  };

  const handleSeniorVerify = async (onboardingId, approve) => {
    setError("");
    setBanner("");
    try {
      const updated = await onboardingApi.seniorVerifyOtp(onboardingId, {
        otp: otpInputs[onboardingId] || "",
        approve,
      });
      setBanner(
        `Onboarding #${onboardingId} ${updated.approval_status} (Link status: ${updated.linked_status}).`
      );
      loadData();
    } catch (err) {
      setError(err.response?.data?.detail || "OTP verification failed.");
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            New Lawyer Onboarding &amp; Senior OTP Verification
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Unlisted advocates verify credentials through AI document checks, Senior Lawyer OTP
            approval, and automatic firm account linking.
          </p>
        </div>

        <div className="flex gap-2 rounded-xl border border-slate-200 bg-white p-1">
          {isApplicantCapable && (
            <button
              onClick={() => setTab("applicant")}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                tab === "applicant" ? "bg-indigo-700 text-white" : "text-slate-600"
              }`}
            >
              My Onboarding
            </button>
          )}
          {isSeniorCapable && (
            <button
              onClick={() => setTab("senior")}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                tab === "senior" ? "bg-indigo-700 text-white" : "text-slate-600"
              }`}
            >
              Senior OTP Approvals ({seniorRequests.length})
            </button>
          )}
        </div>
      </div>

      {banner && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {banner}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      {tab === "applicant" && isApplicantCapable && (
        <div className="space-y-6">
          <form
            onSubmit={handleSubmitRequest}
            className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
              <UserCheck className="h-5 w-5 text-indigo-700" />
              Request Senior-Sponsored Onboarding
            </h2>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <input
                required
                placeholder="Your Enrollment No (e.g. TS/NEW/2026)"
                value={form.enrollment_no}
                onChange={(e) => setForm({ ...form, enrollment_no: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase"
              />
              <input
                required
                placeholder="Bar Council"
                value={form.bar_council}
                onChange={(e) => setForm({ ...form, bar_council: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                required
                placeholder="Senior Lawyer Email or Enrollment No"
                value={form.senior_identifier}
                onChange={(e) => setForm({ ...form, senior_identifier: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                required
                placeholder="Specialization"
                value={form.specialization}
                onChange={(e) => setForm({ ...form, specialization: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                required
                placeholder="Location"
                value={form.location}
                onChange={(e) => setForm({ ...form, location: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-indigo-700 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-800"
            >
              Submit Onboarding Request
            </button>
          </form>

          <div className="space-y-3">
            {myRequests.map((r) => (
              <div
                key={r.onboarding_id}
                className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono text-sm font-bold text-slate-900">
                      {r.enrollment_no}
                    </span>{" "}
                    <span className="text-sm text-slate-600">
                      • Sponsor: {r.senior_name} ({r.senior_lawyer_id})
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs font-semibold">
                    <span className="rounded bg-slate-100 px-2 py-0.5">OTP: {r.otp_status}</span>
                    <span className="rounded bg-indigo-50 px-2 py-0.5 text-indigo-700">
                      AI Doc: {r.ai_verification_status}
                    </span>
                    <span className="rounded bg-emerald-50 px-2 py-0.5 text-emerald-700">
                      Approval: {r.approval_status}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded bg-violet-50 px-2 py-0.5 text-violet-700">
                      <Link2 className="h-3 w-3" />
                      {r.linked_status}
                    </span>
                  </div>
                </div>
                {r.ai_verification_notes && (
                  <p className="text-xs text-slate-600">{r.ai_verification_notes}</p>
                )}

                {r.approval_status === "pending" && (
                  <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-3">
                    <input
                      type="file"
                      accept=".pdf,.jpg,.jpeg,.png,.docx,.txt"
                      onChange={(e) =>
                        setDocFiles({ ...docFiles, [r.onboarding_id]: e.target.files?.[0] || null })
                      }
                      className="text-xs"
                    />
                    <button
                      type="button"
                      onClick={() => handleUploadDoc(r.onboarding_id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      <Upload className="h-3.5 w-3.5" />
                      Upload & AI Verify Document
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "senior" && isSeniorCapable && (
        <div className="space-y-3">
          {seniorRequests.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
              No junior lawyer onboarding requests assigned to you yet.
            </div>
          ) : (
            seniorRequests.map((r) => (
              <div
                key={r.onboarding_id}
                className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="font-bold text-slate-900">
                      {r.applicant_name} ({r.applicant_email})
                    </h3>
                    <p className="text-sm text-slate-600">
                      Enrollment: <span className="font-mono">{r.enrollment_no}</span> •{" "}
                      {r.bar_council} • {r.specialization} ({r.location})
                    </p>
                  </div>
                  <div className="flex gap-2 text-xs font-semibold">
                    <span className="rounded bg-indigo-50 px-2.5 py-0.5 text-indigo-700">
                      AI Doc: {r.ai_verification_status}
                    </span>
                    <span className="rounded bg-emerald-50 px-2.5 py-0.5 text-emerald-700">
                      {r.approval_status} • {r.linked_status}
                    </span>
                  </div>
                </div>
                {r.ai_verification_notes && (
                  <p className="text-xs text-slate-600">{r.ai_verification_notes}</p>
                )}

                {r.approval_status === "pending" && (
                  <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
                    <KeyRound className="h-4 w-4 text-indigo-700" />
                    <input
                      placeholder="Enter 6-digit OTP..."
                      value={otpInputs[r.onboarding_id] || ""}
                      onChange={(e) =>
                        setOtpInputs({ ...otpInputs, [r.onboarding_id]: e.target.value })
                      }
                      className="w-44 rounded-lg border border-slate-300 px-3 py-1.5 font-mono text-sm"
                    />
                    <button
                      onClick={() => handleSeniorVerify(r.onboarding_id, true)}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Verify OTP & Link Junior
                    </button>
                    <button
                      onClick={() => handleSeniorVerify(r.onboarding_id, false)}
                      className="inline-flex items-center gap-1 rounded-lg bg-red-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Reject
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
