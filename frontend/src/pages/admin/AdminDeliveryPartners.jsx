import { useCallback, useEffect, useState } from "react";
import { AlertCircle, Bike, RefreshCw } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import SearchBar from "../../components/SearchBar";
import StatusBadge from "../../components/StatusBadge";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import ConfirmationModal from "../../components/ConfirmationModal";
import { ROLES } from "../../utils/constants";
import { useToast } from "../../hooks/useToast";
import adminService from "../../services/adminService";

export default function AdminDeliveryPartners() {
  const { showToast } = useToast();
  const [partners, setPartners] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [pendingAction, setPendingAction] = useState(null);
  const [busy, setBusy] = useState(false);

  const loadPartners = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { limit: 50 };
      if (search.trim()) params.search = search.trim();
      if (statusFilter !== "ALL") params.status = statusFilter;
      const res = await adminService.listDeliveryPartners(params);
      setPartners(res.data?.delivery_partners || []);
    } catch (err) {
      setError(err?.message || "Failed to load delivery partners");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter]);

  useEffect(() => {
    loadPartners();
  }, [loadPartners]);

  const handleConfirm = async () => {
    if (!pendingAction || busy) return;
    setBusy(true);
    try {
      await adminService.updateDeliveryPartnerStatus(
        pendingAction.partner.user_id,
        {
          status: pendingAction.nextStatus,
          reason: `Admin set delivery partner status to ${pendingAction.nextStatus}`,
        }
      );
      showToast(
        `${pendingAction.partner.name} is now ${pendingAction.nextStatus}`,
        "success"
      );
      setPendingAction(null);
      await loadPartners();
    } catch (err) {
      showToast(err?.message || "Failed to update delivery partner status", "error");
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
              Delivery Partner Management
            </h1>
            <p className="text-sm text-slate-500">
              Monitor fleet activity and manage courier account status while preserving delivery history.
            </p>
          </div>
          <button
            type="button"
            onClick={loadPartners}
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
            placeholder="Search delivery partner by name, email, or ID..."
          />
          <div className="flex flex-wrap gap-2">
            {["ALL", "ACTIVE", "SUSPENDED"].map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={`px-3.5 py-1.5 rounded-full text-xs font-bold border transition ${
                  statusFilter === st
                    ? "bg-navy-900 text-white border-navy-900"
                    : "bg-white text-slate-600 border-slate-200"
                }`}
              >
                {st === "ALL" ? "All Partners" : st}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <LoadingSpinner label="Loading delivery partners..." />
        ) : error ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">{error}</p>
            <button
              type="button"
              onClick={loadPartners}
              className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
            >
              Retry
            </button>
          </div>
        ) : partners.length === 0 ? (
          <EmptyState
            icon={Bike}
            title="No delivery partners found"
            description="No courier accounts match your current filter."
          />
        ) : (
          <div className="space-y-3">
            {partners.map((partner) => {
              const acctStatus = partner.account_status || "ACTIVE";
              const nextStatus = acctStatus === "ACTIVE" ? "SUSPENDED" : "ACTIVE";
              return (
                <div
                  key={partner.user_id}
                  className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card flex flex-wrap items-center justify-between gap-4"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-base font-extrabold text-navy-900">
                        {partner.name}
                      </h2>
                      <StatusBadge status={acctStatus} />
                    </div>
                    <p className="text-xs text-slate-600">
                      {partner.email} • {partner.address}
                    </p>
                    <p className="text-xs font-semibold text-slate-700">
                      Active: {partner.active_deliveries ?? 0} • Completed:{" "}
                      {partner.completed_deliveries ?? 0} • Total:{" "}
                      {partner.total_deliveries ?? 0}
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => setPendingAction({ partner, nextStatus })}
                    className={`px-4 py-2 rounded-xl text-xs font-bold transition ${
                      nextStatus === "SUSPENDED"
                        ? "border border-red-200 text-red-600 hover:bg-red-50"
                        : "bg-emerald-600 hover:bg-emerald-700 text-white"
                    }`}
                  >
                    {nextStatus === "SUSPENDED" ? "Suspend Partner" : "Activate Partner"}
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>

      <ConfirmationModal
        isOpen={Boolean(pendingAction)}
        title={
          pendingAction?.nextStatus === "SUSPENDED"
            ? "Suspend delivery partner?"
            : "Activate delivery partner?"
        }
        message={
          pendingAction
            ? `Update ${pendingAction.partner.name} status to ${pendingAction.nextStatus}? Delivery history will be preserved.`
            : ""
        }
        confirmText={busy ? "Updating..." : "Confirm"}
        variant={pendingAction?.nextStatus === "SUSPENDED" ? "danger" : "primary"}
        onCancel={() => !busy && setPendingAction(null)}
        onConfirm={handleConfirm}
      />
    </DashboardLayout>
  );
}
