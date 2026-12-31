import { useCallback, useEffect, useState } from "react";
import { AlertCircle, RefreshCw, Users } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import SearchBar from "../../components/SearchBar";
import StatusBadge from "../../components/StatusBadge";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import ConfirmationModal from "../../components/ConfirmationModal";
import { ROLE_LABELS, ROLES } from "../../utils/constants";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../hooks/useToast";
import adminService from "../../services/adminService";
import { formatDateTime } from "../../utils/formatters";

const ROLE_FILTERS = ["ALL", ROLES.CUSTOMER, ROLES.RESTAURANT, ROLES.DELIVERY_PARTNER, ROLES.ADMIN];

export default function AdminUsers() {
  const { user: currentUser } = useAuth();
  const { showToast } = useToast();

  const [users, setUsers] = useState([]);
  const [roleFilter, setRoleFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [targetAction, setTargetAction] = useState(null);
  const [busy, setBusy] = useState(false);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { limit: 50 };
      if (roleFilter !== "ALL") params.role = roleFilter;
      if (search.trim()) params.search = search.trim();
      const res = await adminService.listUsers(params);
      setUsers(res.data?.users || []);
    } catch (err) {
      setError(err?.message || "Failed to load platform users");
    } finally {
      setLoading(false);
    }
  }, [roleFilter, search]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const handleConfirmStatusChange = async () => {
    if (!targetAction || busy) return;
    setBusy(true);
    try {
      await adminService.updateUserStatus(targetAction.user.user_id, {
        status: targetAction.nextStatus,
        reason: `Admin set user status to ${targetAction.nextStatus}`,
      });
      showToast(
        `${targetAction.user.name} updated to ${targetAction.nextStatus}`,
        "success"
      );
      setTargetAction(null);
      await loadUsers();
    } catch (err) {
      showToast(err?.message || "Failed to update account status", "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <DashboardLayout role={ROLES.ADMIN}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">
              User Management
            </h1>
            <p className="text-sm text-slate-500">
              Search users by role, review account status, and activate or suspend access.
            </p>
          </div>
          <button
            type="button"
            onClick={loadUsers}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-navy-800"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>

        <div className="space-y-3">
          <SearchBar
            value={search}
            onChange={setSearch}
            placeholder="Search by user name, email, or user ID..."
          />
          <div className="flex flex-wrap gap-2">
            {ROLE_FILTERS.map((role) => (
              <button
                key={role}
                type="button"
                onClick={() => setRoleFilter(role)}
                className={`px-3.5 py-1.5 rounded-full text-xs font-bold border transition ${
                  roleFilter === role
                    ? "bg-navy-900 text-white border-navy-900"
                    : "bg-white text-slate-600 border-slate-200 hover:border-slate-300"
                }`}
              >
                {role === "ALL" ? "All Roles" : ROLE_LABELS[role] || role}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <LoadingSpinner label="Loading platform users..." />
        ) : error ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">{error}</p>
            <button
              type="button"
              onClick={loadUsers}
              className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
            >
              Retry
            </button>
          </div>
        ) : users.length === 0 ? (
          <EmptyState
            icon={Users}
            title="No matching user accounts"
            description="Adjust your role filter or search query."
          />
        ) : (
          <div className="bg-white border border-slate-200/80 rounded-2xl shadow-card overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-xs uppercase tracking-wider text-slate-400">
                  <th className="py-3.5 px-4">User</th>
                  <th className="py-3.5 px-4">Role</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-4">Created</th>
                  <th className="py-3.5 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((entry) => {
                  const status = entry.account_status || "ACTIVE";
                  const isSelf = entry.user_id === currentUser?.user_id;
                  const nextStatus = status === "ACTIVE" ? "SUSPENDED" : "ACTIVE";
                  return (
                    <tr key={entry.user_id} className="hover:bg-slate-50/70">
                      <td className="py-3.5 px-4">
                        <p className="font-bold text-navy-900">{entry.name}</p>
                        <p className="text-xs text-slate-500">{entry.email}</p>
                      </td>
                      <td className="py-3.5 px-4 text-xs font-semibold text-slate-700">
                        {ROLE_LABELS[entry.role] || entry.role}
                      </td>
                      <td className="py-3.5 px-4">
                        <StatusBadge status={status} />
                      </td>
                      <td className="py-3.5 px-4 text-xs text-slate-500">
                        {formatDateTime(entry.created_at)}
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        {isSelf ? (
                          <span className="text-xs text-slate-400 font-medium">
                            Current Admin
                          </span>
                        ) : (
                          <button
                            type="button"
                            onClick={() =>
                              setTargetAction({ user: entry, nextStatus })
                            }
                            className={`px-3 py-1.5 rounded-xl text-xs font-bold transition ${
                              nextStatus === "SUSPENDED"
                                ? "border border-red-200 text-red-600 hover:bg-red-50"
                                : "bg-emerald-600 hover:bg-emerald-700 text-white"
                            }`}
                          >
                            {nextStatus === "SUSPENDED" ? "Suspend" : "Activate"}
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmationModal
        isOpen={Boolean(targetAction)}
        title={
          targetAction?.nextStatus === "SUSPENDED"
            ? "Suspend user account?"
            : "Activate user account?"
        }
        message={
          targetAction
            ? `Change ${targetAction.user.name} (${targetAction.user.email}) status to ${targetAction.nextStatus}? All actions are recorded in audit logs.`
            : ""
        }
        confirmText={busy ? "Updating..." : "Confirm"}
        variant={targetAction?.nextStatus === "SUSPENDED" ? "danger" : "primary"}
        onCancel={() => !busy && setTargetAction(null)}
        onConfirm={handleConfirmStatusChange}
      />
    </DashboardLayout>
  );
}
