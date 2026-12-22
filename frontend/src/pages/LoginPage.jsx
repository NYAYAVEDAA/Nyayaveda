import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { authApi } from "../api/authApi";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [forgotMode, setForgotMode] = useState(false);
  const [resetEmail, setResetEmail] = useState("");
  const [resetOtp, setResetOtp] = useState("");
  const [resetNewPw, setResetNewPw] = useState("");
  const [resetConfirmPw, setResetConfirmPw] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [resetBusy, setResetBusy] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    setSubmitting(true);
    try {
      const user = await login({ email, password });
      if (user.role === "admin") navigate("/admin");
      else navigate("/dashboard");
    } catch (err) {
      setError(err.response?.data?.detail || "Login failed. Check your credentials.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRequestOtp = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    setResetBusy(true);
    try {
      const res = await authApi.forgotPassword({ email: resetEmail });
      setResetOtp("");
      setResetNewPw("");
      setResetConfirmPw("");
      setOtpSent(true);
      setInfo(res.message);
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to send reset OTP.");
    } finally {
      setResetBusy(false);
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    const cleanOtp = resetOtp.trim();
    if (!/^\d{6}$/.test(cleanOtp)) {
      setError("Please enter the 6-digit numeric OTP sent to your registered email.");
      return;
    }
    if (resetNewPw !== resetConfirmPw) {
      setError("New Password and Confirm Password do not match.");
      return;
    }
    setResetBusy(true);
    try {
      const res = await authApi.resetPassword({
        email: resetEmail,
        otp: cleanOtp,
        new_password: resetNewPw,
      });
      setInfo(res.message);
      setForgotMode(false);
      setOtpSent(false);
      setResetOtp("");
      setResetNewPw("");
      setResetConfirmPw("");
      setEmail(resetEmail);
    } catch (err) {
      setError(err.response?.data?.detail || "Password reset failed.");
    } finally {
      setResetBusy(false);
    }
  };

  return (
    <div className="nv-auth"><aside><small>NYAYAVEDA</small><h2>From case file <br/>to courtroom.</h2><p>Keep your research, evidence and drafting together in one workspace.</p></aside><div className="nv-form">
    {new URLSearchParams(location.search).has("ended")&&<p role="status">Your session ended. Sign in to continue.</p>}
      <h1 className="text-2xl font-bold text-slate-900">
        {forgotMode ? "Reset Password via Email OTP" : "Sign in to NYAYAVEDA"}
      </h1>
      <p className="mt-1 text-sm text-slate-600">
        {forgotMode
          ? "Enter your registered email ID to receive a 6-digit reset OTP."
          : "Access your public assistance or private legal workspace."}
      </p>

      {info && (
        <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
          {info}
        </div>
      )}
      {error && (
        <div role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      {!forgotMode ? (
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="sign-email" className="block text-sm font-medium text-slate-700">Email</label>
            <input
              type="email" id="sign-email" autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
            />
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label htmlFor="sign-password" className="block text-sm font-medium text-slate-700">Password</label>
              <button
                type="button"
                onClick={() => {
                  setForgotMode(true);
                  setResetEmail(email);
                  setResetOtp("");
                  setResetNewPw("");
                  setResetConfirmPw("");
                  setOtpSent(false);
                  setError("");
                  setInfo("");
                }}
                className="text-xs font-semibold text-indigo-700 hover:underline"
              >
                Forgot password?
              </button>
            </div>
            <input
              type="password" id="sign-password" autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-indigo-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
          >
            {submitting ? "Signing in..." : "Sign In"}
          </button>
        </form>
      ) : (
        <div className="mt-6 space-y-4">
          <form onSubmit={handleRequestOtp} className="space-y-3">
            <div>
              <label className="block text-sm font-medium text-slate-700">Registered Email</label>
              <input
                type="email"
                required
                value={resetEmail}
                onChange={(e) => setResetEmail(e.target.value)}
                placeholder="you@example.com"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={resetBusy}
              className="w-full rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
            >
              {resetBusy ? "Sending OTP..." : otpSent ? "Resend Reset OTP" : "Send Reset OTP"}
            </button>
          </form>

          {otpSent && (
            <form onSubmit={handleResetPassword} autoComplete="off" className="space-y-3 border-t border-slate-200 pt-4">
              {/* Anchor browser password manager username heuristic away from the OTP input */}
              <input
                type="email"
                name="username"
                autoComplete="username"
                value={resetEmail}
                readOnly
                tabIndex={-1}
                aria-hidden="true"
                className="sr-only"
              />
              <div>
                <label htmlFor="reset-otp-code" className="block text-sm font-medium text-slate-700">
                  6-Digit OTP
                </label>
                <input
                  id="reset-otp-code"
                  name="one_time_code"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  required
                  pattern="\d{6}"
                  maxLength={6}
                  value={resetOtp}
                  onChange={(e) => setResetOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
                  placeholder="Enter 6-digit OTP"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm tracking-widest focus:border-indigo-600 focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="reset-new-password" className="block text-sm font-medium text-slate-700">
                  Enter New Password
                </label>
                <input
                  id="reset-new-password"
                  name="new_password"
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={8}
                  value={resetNewPw}
                  onChange={(e) => setResetNewPw(e.target.value)}
                  placeholder="Min 8 chars, upper, lower, digit, symbol"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="reset-confirm-password" className="block text-sm font-medium text-slate-700">
                  Confirm New Password
                </label>
                <input
                  id="reset-confirm-password"
                  name="confirm_new_password"
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={8}
                  value={resetConfirmPw}
                  onChange={(e) => setResetConfirmPw(e.target.value)}
                  placeholder="Re-enter new password"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-600 focus:outline-none"
                />
                {resetConfirmPw && resetNewPw !== resetConfirmPw && (
                  <p className="mt-1 text-xs font-medium text-red-600">Passwords do not match.</p>
                )}
              </div>
              <button
                type="submit"
                disabled={resetBusy}
                className="w-full rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
              >
                Verify OTP &amp; Set Password
              </button>
            </form>
          )}

          <button
            type="button"
            onClick={() => {
              setForgotMode(false);
              setError("");
              setInfo("");
            }}
            className="w-full text-center text-xs font-semibold text-slate-600 hover:underline"
          >
            Back to Sign In
          </button>
        </div>
      )}

      <p className="mt-5 text-center text-sm text-slate-600">
        New to NYAYAVEDA?{" "}
        <Link to="/register" className="font-semibold text-indigo-700 hover:underline">
          Create an account
        </Link>
      </p>
    </div></div>
  );
}
