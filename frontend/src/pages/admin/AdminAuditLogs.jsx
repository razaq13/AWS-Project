import { useCallback, useEffect, useState } from "react";
import { AlertCircle, RefreshCw, Shield } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import SearchBar from "../../components/SearchBar";
import StatusBadge from "../../components/StatusBadge";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import { ROLES } from "../../utils/constants";
import { useToast } from "../../hooks/useToast";
import adminService from "../../services/adminService";
import { formatDateTime } from "../../utils/formatters";

const ACTION_FILTERS = [
  "ALL",
  "USER_STATUS_UPDATED",
  "RESTAURANT_STATUS_UPDATED",
  "DELIVERY_PARTNER_STATUS_UPDATED",
  "USER_STATUS_UPDATE_BLOCKED",
];

export default function AdminAuditLogs() {
  const { showToast } = useToast();
  const [logs, setLogs] = useState([]);
  const [nextCursor, setNextCursor] = useState(null);
  const [hasMore, setHasMore] = useState(false);
  const [actionFilter, setActionFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { limit: 25 };
      if (actionFilter !== "ALL") params.action = actionFilter;
      if (search.trim()) params.search = search.trim();
      const res = await adminService.listAuditLogs(params);
      setLogs(res.data?.audit_logs || []);
      setNextCursor(res.data?.next_cursor || null);
      setHasMore(Boolean(res.data?.has_more));
    } catch (err) {
      setError(err?.message || "Failed to load audit logs");
    } finally {
      setLoading(false);
    }
  }, [actionFilter, search]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  const handleLoadMore = async () => {
    if (!nextCursor || loadingMore) return;
    setLoadingMore(true);
    try {
      const params = { limit: 25, cursor: nextCursor };
      if (actionFilter !== "ALL") params.action = actionFilter;
      if (search.trim()) params.search = search.trim();
      const res = await adminService.listAuditLogs(params);
      setLogs((prev) => [...prev, ...(res.data?.audit_logs || [])]);
      setNextCursor(res.data?.next_cursor || null);
      setHasMore(Boolean(res.data?.has_more));
    } catch (err) {
      showToast(err?.message || "Could not load older audit logs", "error");
    } finally {
      setLoadingMore(false);
    }
  };

  return (
    <DashboardLayout role={ROLES.ADMIN}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">
              Administrator Audit Logs
            </h1>
            <p className="text-sm text-slate-500">
              Immutable security &amp; governance trail stored in FoodDelivery_AuditLogs.
            </p>
          </div>
          <button
            type="button"
            onClick={loadLogs}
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
            placeholder="Search by action, target ID, or admin email..."
          />
          <div className="flex flex-wrap gap-2">
            {ACTION_FILTERS.map((act) => (
              <button
                key={act}
                type="button"
                onClick={() => setActionFilter(act)}
                className={`px-3 py-1.5 rounded-full text-xs font-bold border transition ${
                  actionFilter === act
                    ? "bg-navy-900 text-white border-navy-900"
                    : "bg-white text-slate-600 border-slate-200"
                }`}
              >
                {act === "ALL" ? "All Actions" : act.replace(/_/g, " ")}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <LoadingSpinner label="Loading audit trail..." />
        ) : error ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">{error}</p>
            <button
              type="button"
              onClick={loadLogs}
              className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
            >
              Retry
            </button>
          </div>
        ) : logs.length === 0 ? (
          <EmptyState
            icon={Shield}
            title="No audit records found"
            description="Administrative state changes will appear here automatically."
          />
        ) : (
          <div className="space-y-4">
            <div className="bg-white border border-slate-200/80 rounded-2xl shadow-card overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="border-b border-slate-100 text-xs uppercase tracking-wider text-slate-400">
                    <th className="py-3.5 px-4">Timestamp</th>
                    <th className="py-3.5 px-4">Admin</th>
                    <th className="py-3.5 px-4">Action</th>
                    <th className="py-3.5 px-4">Target Resource</th>
                    <th className="py-3.5 px-4">Change</th>
                    <th className="py-3.5 px-4">Result</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {logs.map((entry) => (
                    <tr key={entry.audit_id} className="hover:bg-slate-50/70">
                      <td className="py-3.5 px-4 text-slate-500 whitespace-nowrap">
                        {formatDateTime(entry.created_at)}
                      </td>
                      <td className="py-3.5 px-4">
                        <p className="font-bold text-navy-900">
                          {entry.admin_email || entry.admin_id}
                        </p>
                      </td>
                      <td className="py-3.5 px-4 font-bold text-navy-900">
                        {entry.action.replace(/_/g, " ")}
                      </td>
                      <td className="py-3.5 px-4 text-slate-700">
                        {entry.target_type}:{entry.target_id}
                      </td>
                      <td className="py-3.5 px-4 text-slate-700">
                        {entry.previous_value} →{" "}
                        <span className="font-bold">{entry.new_value}</span>
                      </td>
                      <td className="py-3.5 px-4">
                        <StatusBadge status={entry.result} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {hasMore && (
              <div className="text-center">
                <button
                  type="button"
                  disabled={loadingMore}
                  onClick={handleLoadMore}
                  className="px-5 py-2.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-navy-900 disabled:opacity-50"
                >
                  {loadingMore ? "Loading..." : "Load Older Logs"}
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
