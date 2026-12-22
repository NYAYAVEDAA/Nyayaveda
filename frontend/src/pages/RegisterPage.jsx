import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth, LAWYER_ROLES } from "../context/AuthContext";

const ROLE_OPTIONS = [
  { value: "public_user", label: "Public User (Seek Legal Assistance)" },
  { value: "advocate", label: "Advocate (Independent Legal Practitioner)" },
  { value: "senior", label: "Senior Lawyer (Firm / Team Lead)" },
  { value: "junior", label: "Junior Lawyer (Associate)" },
];

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    name: "",
    email: "",
    phone: "",
    password: "",
    role: "public_user",
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleChange = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const user = await register({
        ...form,
        phone: form.phone || null,
      });
      if (LAWYER_ROLES.has(user.role)) {
        navigate("/lawyer/verification");
      } else {
        navigate("/dashboard");
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="nv-auth"><aside><small>NYAYAVEDA</small><h2>Set up your <br/>workspace.</h2><p>Choose your role to access the right tools for your practice or consultation.</p></aside><div className="nv-form">
      <h1 className="text-2xl font-bold text-slate-900">Create your NYAYAVEDA account</h1>
      <p className="mt-1 text-sm text-slate-600">
        Select your role to unlock the right legal workflow and permissions.
      </p>

      {error && (
        <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        <div>
          <label htmlFor="register-role" className="block text-sm font-medium text-slate-700">Account Role</label>
          <select
            id="register-role" name="role"
            value={form.role}
            onChange={handleChange}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
          >
            {ROLE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="register-name" className="block text-sm font-medium text-slate-700">Full Name</label>
          <input
            id="register-name" name="name"
            required
            minLength={2}
            value={form.name}
            onChange={handleChange}
            placeholder="Adv. Meera Sharma"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="register-email" className="block text-sm font-medium text-slate-700">Email</label>
            <input
              id="register-email" name="email"
              type="email"
              required
              value={form.email}
              onChange={handleChange}
              placeholder="meera@law.in"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="register-phone" className="block text-sm font-medium text-slate-700">Phone</label>
            <input
              id="register-phone" name="phone"
              value={form.phone}
              onChange={handleChange}
              placeholder="+91 9876543210"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label htmlFor="register-password" className="block text-sm font-medium text-slate-700">
            Password (min 8 chars: uppercase, lowercase, number & symbol)
          </label>
          <input
            id="register-password" name="password"
            type="password"
            required
            minLength={8}
            value={form.password}
            onChange={handleChange}
            placeholder="Choose a unique password" autoComplete="new-password"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
          />
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-lg bg-indigo-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
        >
          {submitting ? "Creating account..." : "Create Account"}
        </button>
      </form>

      <p className="mt-5 text-center text-sm text-slate-600">
        Already registered?{" "}
        <Link to="/login" className="font-semibold text-indigo-700 hover:underline">
          Sign in
        </Link>
      </p>
    </div></div>
  );
}
