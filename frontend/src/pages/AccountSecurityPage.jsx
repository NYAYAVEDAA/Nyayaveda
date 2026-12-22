import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { authApi } from "../api/authApi";
import { lockDevice, notifyTabs } from "../components/DeviceGuard";
import { useAuth } from "../context/AuthContext";

export default function AccountSecurityPage() {
  const { user, setUser, logoutAllDevices } = useAuth();
  const navigate = useNavigate();

  const [sessions, setSessions] = useState(null);
  const [privacyNotice, setPrivacyNotice] = useState(null);
  const [dsrType, setDsrType] = useState("access_export");
  const [dsrDetails, setDsrDetails] = useState("");

  useEffect(() => {
    authApi
      .listSessions()
      .then(setSessions)
      .catch(() =>
        setError("Unable to verify device sessions. Reload to try again."),
      );
    authApi
      .getPrivacyNotice()
      .then(setPrivacyNotice)
      .catch(() => {});
  }, []);

  const [profile, setProfile] = useState({
    name: user?.name || "",
    phone: user?.phone || "",
  });
  const [passwords, setPasswords] = useState({
    current_password: "",
    new_password: "",
  });
  const [showForgotReset, setShowForgotReset] = useState(false);
  const [resetForm, setResetForm] = useState({
    otp: "",
    new_password: "",
  });
  const [resetOtpSent, setResetOtpSent] = useState(false);
  const [resetBusy, setResetBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const handleProfileSave = async (e) => {
    e.preventDefault();
    setMessage("");
    setError("");
    try {
      const updated = await authApi.updateMe(profile);
      setUser(updated);
      setMessage("Profile updated successfully.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update profile.");
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setMessage("");
    setError("");
    try {
      await authApi.changePassword(passwords);
      setPasswords({ current_password: "", new_password: "" });
      notifyTabs();
      setUser(null);
      navigate("/login?ended=1", { replace: true });
    } catch (err) {
      setError(err.response?.data?.detail || "Could not change password.");
    }
  };

  const handleSendResetOtp = async () => {
    if (!user?.email) return;
    setMessage("");
    setError("");
    setResetBusy(true);
    try {
      const res = await authApi.forgotPassword({ email: user.email });
      setResetOtpSent(true);
      setMessage(res.message || `Reset OTP sent to ${user.email}.`);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Could not send password reset OTP.",
      );
    } finally {
      setResetBusy(false);
    }
  };

  const handleConfirmOtpReset = async (e) => {
    e.preventDefault();
    if (!user?.email) return;
    setMessage("");
    setError("");
    setResetBusy(true);
    try {
      const res = await authApi.resetPassword({
        email: user.email,
        otp: resetForm.otp.trim(),
        new_password: resetForm.new_password,
      });
      setResetForm({ otp: "", new_password: "" });
      setResetOtpSent(false);
      setShowForgotReset(false);
      setMessage(res.message || "Password reset via email OTP.");
      notifyTabs();
      setUser(null);
      navigate("/login");
    } catch (err) {
      setError(err.response?.data?.detail || "Invalid OTP or weak password.");
    } finally {
      setResetBusy(false);
    }
  };

  const handleDeactivate = async () => {
    if (
      !window.confirm(
        "Deactivate your account? You will no longer be able to sign in.",
      )
    )
      return;
    try {
      await authApi.deactivate();
      notifyTabs();
      setUser(null);
      navigate("/login");
    } catch {
      setError("Account deactivation could not be confirmed. Please retry.");
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-bold text-slate-900">Account & Security</h1>

      {message && (
        <div
          role="status"
          className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800"
        >
          {message}
        </div>
      )}
      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700"
        >
          {error}
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold text-slate-900">
            Active Sessions & Device Security
          </h2>
          <button
            type="button"
            onClick={async () => {
              try {
                await logoutAllDevices();
                navigate("/login");
              } catch {
                setError(
                  "Sign-out on all devices could not be confirmed. Please retry.",
                );
              }
            }}
            className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
          >
            Logout All Devices
          </button>
        </div>
        <p className="text-sm text-slate-600">
          This workspace locks after 15 minutes without interaction. Save open
          work before stepping away. Locking signs out this browser only.
        </p>
        {!sessions && !error && <p role="status">Checking devices…</p>}
        <div className="max-h-80 overflow-auto space-y-2">
          {sessions?.map((s) => (
            <div
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm"
              key={s.session_id}
            >
              <div>
                <strong>
                  {s.current ? "This device" : "Session #" + s.session_id}
                </strong>
                <span
                  className={
                    "ml-3 font-medium " +
                    (s.is_active ? "text-emerald-800" : "text-slate-600")
                  }
                >
                  {s.expired ? "Expired" : s.is_active ? "Active" : "Revoked"}
                </span>
                {s.is_suspicious && (
                  <span className="ml-2 text-amber-800">
                    Unfamiliar network
                  </span>
                )}
                <p className="mt-1 text-xs text-slate-600">
                  Last seen {new Date(s.last_seen_at).toLocaleString("en-IN")} ·{" "}
                  {s.ip_address || "Unknown network"}
                </p>
              </div>
              {s.is_active && (
                <button
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 font-semibold"
                  onClick={async () => {
                    if (s.current) {
                      lockDevice();
                      return;
                    }
                    try {
                      await authApi.revokeSession(s.session_id);
                      setSessions(await authApi.listSessions());
                      setMessage("Session revoked.");
                    } catch {
                      setError(
                        "Unable to confirm revocation. Refresh the device list and retry.",
                      );
                    }
                  }}
                >
                  {s.current ? "Lock device" : "Revoke #" + s.session_id}
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
      <form
        onSubmit={handleProfileSave}
        className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <h2 className="text-lg font-semibold text-slate-900">
          Profile Details
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-sm font-medium text-slate-700">
              Full Name
            </label>
            <input
              required
              minLength={2}
              value={profile.name}
              onChange={(e) => setProfile({ ...profile, name: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">
              Phone
            </label>
            <input
              value={profile.phone}
              onChange={(e) =>
                setProfile({ ...profile, phone: e.target.value })
              }
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>
        <button
          type="submit"
          className="rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800"
        >
          Save Profile
        </button>
      </form>

      <form
        onSubmit={handlePasswordChange}
        className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <h2 className="text-lg font-semibold text-slate-900">
          Change Password
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-sm font-medium text-slate-700">
              Current Password
            </label>
            <input
              type="password"
              required
              value={passwords.current_password}
              onChange={(e) =>
                setPasswords({ ...passwords, current_password: e.target.value })
              }
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700">
              New Password
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={passwords.new_password}
              onChange={(e) =>
                setPasswords({ ...passwords, new_password: e.target.value })
              }
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="submit"
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
          >
            Update Password
          </button>
          <button
            type="button"
            onClick={() => {
              setShowForgotReset((v) => !v);
              setError("");
            }}
            className="text-sm font-semibold text-indigo-700 hover:underline"
          >
            {showForgotReset
              ? "Hide Email OTP Reset"
              : "Forgot password? Reset via Email OTP"}
          </button>
        </div>
      </form>

      {showForgotReset && (
        <form
          onSubmit={handleConfirmOtpReset}
          className="space-y-4 rounded-xl border border-indigo-200 bg-indigo-50/40 p-6 shadow-sm"
        >
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Forgot Password — Verify via Registered Email OTP
            </h3>
            <p className="mt-1 text-xs text-slate-600">
              Send a 6-digit single-use OTP to your registered email (
              {user?.email}) to reset your password and revoke prior sessions.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              disabled={resetBusy}
              onClick={handleSendResetOtp}
              className="rounded-lg bg-indigo-700 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
            >
              {resetBusy
                ? "Sending..."
                : resetOtpSent
                  ? "Resend Reset OTP"
                  : "Send Reset OTP"}
            </button>
            {resetOtpSent && (
              <span className="text-xs font-medium text-emerald-700">
                OTP dispatched to {user?.email}.
              </span>
            )}
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-slate-700">
                6-Digit Email OTP
              </label>
              <input
                type="text"
                required
                pattern="\d{6}"
                maxLength={6}
                placeholder="123456"
                value={resetForm.otp}
                onChange={(e) =>
                  setResetForm({ ...resetForm, otp: e.target.value })
                }
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700">
                New Strong Password
              </label>
              <input
                type="password"
                required
                minLength={8}
                placeholder="Min 8 chars, upper, lower, digit, symbol"
                value={resetForm.new_password}
                onChange={(e) =>
                  setResetForm({ ...resetForm, new_password: e.target.value })
                }
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={resetBusy}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            Verify OTP & Reset Password
          </button>
        </form>
      )}

      <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-6 shadow-sm space-y-3">
        <h2 className="text-lg font-semibold text-slate-900">
          DPDP Privacy Notice & Rights
        </h2>
        {privacyNotice && (
          <p className="text-xs text-slate-600">
            Version: <strong>{privacyNotice.notice_version}</strong> •
            Retention: {privacyNotice.retention_days} days •{" "}
            {privacyNotice.compliance_disclaimer}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={async () => {
              await authApi.recordConsent({
                purpose: "legal_case_processing",
                granted: true,
              });
              setMessage("DPDP consent preference recorded.");
            }}
            className="rounded-lg bg-indigo-700 px-3 py-1.5 text-xs font-semibold text-white"
          >
            Confirm Case Processing Consent
          </button>
          <button
            type="button"
            onClick={async () => {
              const bundle = await authApi.exportMyData();
              setMessage(
                `Data access bundle prepared (${bundle.owned_case_count} cases, ${bundle.consultation_count} consultations).`,
              );
            }}
            className="rounded-lg border border-indigo-300 bg-white px-3 py-1.5 text-xs font-semibold text-indigo-700"
          >
            Export My Personal Data (DPDP)
          </button>
        </div>
        <div className="flex flex-wrap gap-2 pt-2">
          <select
            value={dsrType}
            onChange={(e) => setDsrType(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          >
            <option value="access_export">Access Request</option>
            <option value="correction">Correction Request</option>
            <option value="erasure">Erasure Request</option>
          </select>
          <input
            placeholder="Request details..."
            value={dsrDetails}
            onChange={(e) => setDsrDetails(e.target.value)}
            className="min-w-[200px] flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          />
          <button
            type="button"
            onClick={async () => {
              await authApi.submitDsr({
                request_type: dsrType,
                details: dsrDetails || null,
              });
              setDsrDetails("");
              setMessage("DPDP request submitted.");
            }}
            className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
          >
            Submit DPDP Request
          </button>
        </div>
      </div>

      <div className="rounded-xl border border-red-200 bg-red-50 p-6">
        <h2 className="text-base font-semibold text-red-900">Danger Zone</h2>
        <p className="mt-1 text-sm text-red-700">
          Deactivating your account immediately revokes platform access.
        </p>
        <button
          type="button"
          onClick={handleDeactivate}
          className="mt-3 rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-semibold text-red-700 hover:bg-red-100"
        >
          Deactivate My Account
        </button>
      </div>
    </div>
  );
}
