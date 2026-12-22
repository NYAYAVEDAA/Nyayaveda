import { useEffect, useState } from "react";
import { Building2, UserPlus, Trash2, ShieldCheck } from "lucide-react";
import { firmApi } from "../api/firmApi";
import { useAuth } from "../context/AuthContext";

const FIRM_ROLES = [
  { value: "partner", label: "Partner" },
  { value: "associate", label: "Associate" },
  { value: "junior_advocate", label: "Junior Advocate" },
  { value: "paralegal", label: "Paralegal" },
];

const PERM_KEYS = [
  { key: "can_create_cases", label: "Create Cases" },
  { key: "can_manage_team", label: "Manage Team" },
  { key: "can_approve_drafts", label: "Approve Drafts" },
  { key: "can_view_all_cases", label: "View All Cases" },
];

export default function FirmTeamPage() {
  const { user } = useAuth();
  const [firms, setFirms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");

  const [newFirm, setNewFirm] = useState({
    name: "",
    city: "",
    practice_areas: "",
    description: "",
  });

  const [memberDrafts, setMemberDrafts] = useState({});

  const canCreateFirm = ["senior", "advocate", "admin"].includes(user.role);

  const loadFirms = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await firmApi.getMyFirms();
      setFirms(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load firms.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFirms();
  }, []);

  const handleCreateFirm = async (e) => {
    e.preventDefault();
    setError("");
    setBanner("");
    try {
      await firmApi.createFirm(newFirm);
      setNewFirm({ name: "", city: "", practice_areas: "", description: "" });
      setBanner("Law firm created successfully.");
      loadFirms();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create law firm.");
    }
  };

  const getDraft = (firmId) =>
    memberDrafts[firmId] || {
      email: "",
      role_in_firm: "junior_advocate",
      permissions: {
        can_create_cases: true,
        can_manage_team: false,
        can_approve_drafts: false,
        can_view_all_cases: false,
      },
    };

  const handleAddMember = async (e, firmId) => {
    e.preventDefault();
    setError("");
    setBanner("");
    const draft = getDraft(firmId);
    try {
      const updated = await firmApi.addMember(firmId, draft);
      setMemberDrafts({ ...memberDrafts, [firmId]: undefined });
      const invited = (updated.invitations || []).some(
        (i) => i.email.toLowerCase() === draft.email.trim().toLowerCase() && i.status === "pending"
      );
      setBanner(
        invited
          ? `Invitation created for ${draft.email}. Once they register at /register as a lawyer, they will automatically join this firm.`
          : `Added ${draft.email} to firm #${firmId}.`
      );
      loadFirms();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not add team member.");
    }
  };

  const handleTogglePermission = async (firmId, member, permKey) => {
    setError("");
    setBanner("");
    try {
      await firmApi.updateMember(firmId, member.team_id, {
        permissions: {
          ...member.permissions,
          [permKey]: !member.permissions[permKey],
        },
      });
      loadFirms();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update member permissions.");
    }
  };

  const handleRemoveMember = async (firmId, member) => {
    if (!window.confirm(`Remove ${member.user_name} from this firm?`)) return;
    setError("");
    setBanner("");
    try {
      await firmApi.removeMember(firmId, member.team_id);
      setBanner(`Removed ${member.user_name} from team.`);
      loadFirms();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not remove member.");
    }
  };

  const handleRevokeInvitation = async (firmId, inv) => {
    setError("");
    setBanner("");
    try {
      await firmApi.revokeInvitation(firmId, inv.invitation_id);
      setBanner(`Revoked pending invitation for ${inv.email}.`);
      loadFirms();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not revoke invitation.");
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Firm & Team Management</h1>
        <p className="mt-1 text-sm text-slate-600">
          Create law firm workspaces, onboard advocate teams, and configure granular RBAC
          permissions per member.
        </p>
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

      {canCreateFirm && (
        <form
          onSubmit={handleCreateFirm}
          className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <div className="flex items-center gap-2">
            <Building2 className="h-5 w-5 text-indigo-700" />
            <h2 className="text-lg font-semibold text-slate-900">Create a Law Firm Workspace</h2>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <input
              required
              minLength={2}
              placeholder="Firm Name (e.g. Reddy & Associates)"
              value={newFirm.name}
              onChange={(e) => setNewFirm({ ...newFirm, name: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="City (e.g. Hyderabad)"
              value={newFirm.city}
              onChange={(e) => setNewFirm({ ...newFirm, city: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              placeholder="Practice Areas (e.g. Criminal, Corporate)"
              value={newFirm.practice_areas}
              onChange={(e) => setNewFirm({ ...newFirm, practice_areas: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <textarea
            rows={2}
            placeholder="Brief description of firm services..."
            value={newFirm.description}
            onChange={(e) => setNewFirm({ ...newFirm, description: e.target.value })}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />

          <button
            type="submit"
            className="rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800"
          >
            Create Firm
          </button>
        </form>
      )}

      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading law firms...
        </div>
      ) : firms.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          You are not part of any law firm yet.
        </div>
      ) : (
        <div className="space-y-6">
          {firms.map((firm) => {
            const myMembership = firm.members.find((m) => m.user_id === user.user_id);
            const canManage =
              user.role === "admin" ||
              firm.owner_user_id === user.user_id ||
              myMembership?.permissions?.can_manage_team;
            const draft = getDraft(firm.firm_id);

            return (
              <div
                key={firm.firm_id}
                className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-xl font-bold text-slate-900">{firm.name}</h3>
                      <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold uppercase text-emerald-700">
                        {firm.status}
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-slate-600">
                      Owner: <span className="font-medium">{firm.owner_name}</span>
                      {firm.city && ` • ${firm.city}`}
                      {firm.practice_areas && ` • ${firm.practice_areas}`}
                    </p>
                    {firm.description && (
                      <p className="mt-1 text-sm text-slate-500">{firm.description}</p>
                    )}
                  </div>
                  <span className="rounded-lg bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
                    {firm.members.length} Team Members
                  </span>
                </div>

                <div className="overflow-x-auto rounded-xl border border-slate-200">
                  <table className="min-w-full divide-y divide-slate-200 text-sm">
                    <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                      <tr>
                        <th className="px-4 py-2.5">Member</th>
                        <th className="px-4 py-2.5">Firm Role</th>
                        <th className="px-4 py-2.5">Permissions</th>
                        {canManage && <th className="px-4 py-2.5 text-right">Actions</th>}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {firm.members.map((m) => {
                        const isOwner = m.user_id === firm.owner_user_id;
                        return (
                          <tr key={m.team_id}>
                            <td className="px-4 py-3">
                              <div className="font-medium text-slate-900">{m.user_name}</div>
                              <div className="text-xs text-slate-500">
                                {m.user_email} ({m.user_role})
                              </div>
                            </td>
                            <td className="px-4 py-3">
                              <span className="inline-flex items-center gap-1 rounded bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                                <ShieldCheck className="h-3.5 w-3.5" />
                                {m.role_in_firm.replace("_", " ")}
                              </span>
                            </td>
                            <td className="px-4 py-3">
                              <div className="flex flex-wrap gap-1.5">
                                {PERM_KEYS.map(({ key, label }) => {
                                  const enabled = m.permissions[key];
                                  return (
                                    <button
                                      key={key}
                                      type="button"
                                      disabled={!canManage || isOwner}
                                      onClick={() => handleTogglePermission(firm.firm_id, m, key)}
                                      className={`rounded px-2 py-0.5 text-xs font-medium transition ${
                                        enabled
                                          ? "bg-emerald-100 text-emerald-800"
                                          : "bg-slate-100 text-slate-400"
                                      } ${canManage && !isOwner ? "cursor-pointer hover:opacity-80" : "cursor-default"}`}
                                    >
                                      {enabled ? "✓ " : "✕ "}
                                      {label}
                                    </button>
                                  );
                                })}
                              </div>
                            </td>
                            {canManage && (
                              <td className="px-4 py-3 text-right">
                                {!isOwner && (
                                  <button
                                    onClick={() => handleRemoveMember(firm.firm_id, m)}
                                    className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-2.5 py-1 text-xs font-semibold text-red-700 hover:bg-red-50"
                                  >
                                    <Trash2 className="h-3.5 w-3.5" />
                                    Remove
                                  </button>
                                )}
                              </td>
                            )}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                {firm.invitations && firm.invitations.length > 0 && (
                  <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
                    <div className="mb-2 text-xs font-semibold uppercase text-amber-800">
                      Pending Invitations (Awaiting Lawyer Registration)
                    </div>
                    <div className="space-y-2">
                      {firm.invitations.map((inv) => (
                        <div
                          key={inv.invitation_id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-white px-3 py-2 text-sm"
                        >
                          <div>
                            <span className="font-medium text-slate-900">{inv.email}</span>
                            <span className="ml-2 rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800">
                              {inv.role_in_firm.replace("_", " ")} • pending signup
                            </span>
                          </div>
                          {canManage && (
                            <button
                              type="button"
                              onClick={() => handleRevokeInvitation(firm.firm_id, inv)}
                              className="rounded-lg border border-red-200 px-2.5 py-1 text-xs font-semibold text-red-700 hover:bg-red-50"
                            >
                              Revoke
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {canManage && (
                  <form
                    onSubmit={(e) => handleAddMember(e, firm.firm_id)}
                    className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4"
                  >
                    <div className="flex items-center gap-1.5 text-xs font-semibold uppercase text-slate-700">
                      <UserPlus className="h-4 w-4 text-indigo-700" />
                      Add or Invite Lawyer to Team (Registered or Unregistered)
                    </div>
                    <div className="flex flex-wrap items-center gap-3">
                      <input
                        type="email"
                        required
                        placeholder="Lawyer email (registered or new, e.g. junior@law.in)"
                        value={draft.email}
                        onChange={(e) =>
                          setMemberDrafts({
                            ...memberDrafts,
                            [firm.firm_id]: { ...draft, email: e.target.value },
                          })
                        }
                        className="min-w-[220px] flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                      />
                      <select
                        value={draft.role_in_firm}
                        onChange={(e) =>
                          setMemberDrafts({
                            ...memberDrafts,
                            [firm.firm_id]: { ...draft, role_in_firm: e.target.value },
                          })
                        }
                        className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                      >
                        {FIRM_ROLES.map((r) => (
                          <option key={r.value} value={r.value}>
                            {r.label}
                          </option>
                        ))}
                      </select>
                      <button
                        type="submit"
                        className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
                      >
                        Add / Invite Member
                      </button>
                    </div>
                  </form>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
