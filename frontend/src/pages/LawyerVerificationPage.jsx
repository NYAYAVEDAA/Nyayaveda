import { useEffect, useState } from "react";
import { Upload, BadgeCheck, Clock, AlertTriangle } from "lucide-react";
import { lawyerApi } from "../api/lawyerApi";

const STATUS_BADGES = {
  pending: {
    label: "Pending Document Upload",
    cls: "bg-slate-100 text-slate-700",
    Icon: Clock,
  },
  under_review: {
    label: "Under Admin Review",
    cls: "bg-amber-50 text-amber-800 border border-amber-200",
    Icon: Clock,
  },
  verified: {
    label: "Verified Professional",
    cls: "bg-emerald-50 text-emerald-800 border border-emerald-200",
    Icon: BadgeCheck,
  },
  rejected: {
    label: "Verification Rejected",
    cls: "bg-red-50 text-red-800 border border-red-200",
    Icon: AlertTriangle,
  },
};

export default function LawyerVerificationPage() {
  const [profile, setProfile] = useState(null);
  const [form, setForm] = useState({
    bar_council: "",
    enrollment_no: "",
    specialization: "",
    jurisdiction: "",
    location: "",
    experience_years: 0,
    languages: "English, Hindi",
    consultation_modes: "online, in_person",
    bio: "",
  });
  const [selectedFile, setSelectedFile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const loadProfile = async () => {
      try {
        const data = await lawyerApi.getMyProfile();
        setProfile(data);
        setForm({
          bar_council: data.bar_council,
          enrollment_no: data.enrollment_no,
          specialization: data.specialization,
          jurisdiction: data.jurisdiction,
          location: data.location,
          experience_years: data.experience_years,
          languages: data.languages || "English, Hindi",
          consultation_modes: data.consultation_modes || "online, in_person",
          bio: data.bio || "",
        });
      } catch (err) {
        if (err.response?.status !== 404) {
          setError("Failed to load lawyer profile.");
        }
      } finally {
        setLoading(false);
      }
    };
    loadProfile();
  }, []);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMessage("");
    setError("");
    try {
      const updated = await lawyerApi.upsertProfile({
        ...form,
        experience_years: Number(form.experience_years) || 0,
        bio: form.bio || null,
      });
      setProfile(updated);
      setMessage("Professional details saved.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save lawyer profile.");
    } finally {
      setSaving(false);
    }
  };

  const handleUploadDoc = async (e) => {
    e.preventDefault();
    if (!selectedFile) return;
    setUploading(true);
    setMessage("");
    setError("");
    try {
      const updated = await lawyerApi.uploadDocument(selectedFile);
      setProfile(updated);
      setSelectedFile(null);
      setMessage("Verification document uploaded and submitted for Admin review.");
    } catch (err) {
      setError(err.response?.data?.detail || "Document upload failed.");
    } finally {
      setUploading(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-10 text-sm text-slate-500">
        Loading professional profile...
      </div>
    );
  }

  const badge = STATUS_BADGES[profile?.verification_status || "pending"];
  const BadgeIcon = badge.Icon;

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Lawyer Registration & Professional Verification
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Submit your Bar Council credentials and supporting document for Admin verification.
          </p>
        </div>

        {profile && (
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${badge.cls}`}
          >
            <BadgeIcon className="h-4 w-4" />
            {badge.label}
          </span>
        )}
      </div>

      {profile?.verification_notes && (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700">
          <span className="font-semibold">Admin Review Notes:</span> {profile.verification_notes}
        </div>
      )}

      {message && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {message}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      <form
        onSubmit={handleSaveProfile}
        className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <h2 className="text-lg font-semibold text-slate-900">1. Bar Council & Practice Details</h2>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-sm font-medium text-slate-700">Bar Council</label>
            <input
              required
              value={form.bar_council}
              onChange={(e) => setForm({ ...form, bar_council: e.target.value })}
              placeholder="Bar Council of Telangana"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Enrollment Number</label>
            <input
              required
              value={form.enrollment_no}
              onChange={(e) => setForm({ ...form, enrollment_no: e.target.value })}
              placeholder="TS/1234/2018"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Specialization</label>
            <input
              required
              value={form.specialization}
              onChange={(e) => setForm({ ...form, specialization: e.target.value })}
              placeholder="Criminal Law, Constitutional Law"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Jurisdiction</label>
            <input
              required
              value={form.jurisdiction}
              onChange={(e) => setForm({ ...form, jurisdiction: e.target.value })}
              placeholder="High Court of Telangana"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Location / City</label>
            <input
              required
              value={form.location}
              onChange={(e) => setForm({ ...form, location: e.target.value })}
              placeholder="Hyderabad"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Experience (Years)</label>
            <input
              type="number"
              min={0}
              max={80}
              value={form.experience_years}
              onChange={(e) => setForm({ ...form, experience_years: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Languages Spoken</label>
            <input
              required
              value={form.languages}
              onChange={(e) => setForm({ ...form, languages: e.target.value })}
              placeholder="English, Telugu, Hindi"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">Consultation Modes</label>
            <input
              required
              value={form.consultation_modes}
              onChange={(e) => setForm({ ...form, consultation_modes: e.target.value })}
              placeholder="online, in_person"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700">Professional Bio</label>
          <textarea
            rows={3}
            value={form.bio}
            onChange={(e) => setForm({ ...form, bio: e.target.value })}
            placeholder="Brief summary of practice areas, courts, and experience..."
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-indigo-700 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
        >
          {saving ? "Saving..." : profile ? "Update Profile" : "Save Profile"}
        </button>
      </form>

      <form
        onSubmit={handleUploadDoc}
        className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <h2 className="text-lg font-semibold text-slate-900">
          2. Bar Council Certificate / ID Upload
        </h2>
        <p className="text-sm text-slate-600">
          Accepted formats: PDF, JPG, PNG (max 10 MB).{" "}
          {!profile && (
            <span className="font-medium text-amber-700">
              Save your profile details above before uploading.
            </span>
          )}
        </p>

        {profile?.verification_doc_name && (
          <div className="rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">
            Uploaded document: <span className="font-medium">{profile.verification_doc_name}</span>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-3">
          <input
            type="file"
            accept=".pdf,.jpg,.jpeg,.png"
            disabled={!profile}
            onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
            className="text-sm text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-indigo-700 hover:file:bg-indigo-100"
          />
          <button
            type="submit"
            disabled={!profile || !selectedFile || uploading}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
          >
            <Upload className="h-4 w-4" />
            {uploading ? "Uploading..." : "Upload Document"}
          </button>
        </div>
      </form>
    </div>
  );
}
