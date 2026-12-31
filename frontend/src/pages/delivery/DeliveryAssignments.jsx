import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  Bike,
  MapPin,
  Package,
  RefreshCw,
  Store,
} from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import StatusBadge from "../../components/StatusBadge";
import { DELIVERY_STATUS, ROLES } from "../../utils/constants";
import deliveryService from "../../services/deliveryService";
import { useToast } from "../../hooks/useToast";
import { formatCurrency, formatDateTime } from "../../utils/formatters";

const NEXT_ACTION_CONFIG = {
  [DELIVERY_STATUS.ASSIGNED]: {
    nextStatus: DELIVERY_STATUS.PICKED_UP,
    label: "Mark Picked Up",
    cls: "bg-brand-500 hover:bg-brand-600 text-white",
  },
  [DELIVERY_STATUS.PICKED_UP]: {
    nextStatus: DELIVERY_STATUS.IN_TRANSIT,
    label: "Mark In Transit",
    cls: "bg-blue-600 hover:bg-blue-700 text-white",
  },
  [DELIVERY_STATUS.IN_TRANSIT]: {
    nextStatus: DELIVERY_STATUS.DELIVERED,
    label: "Mark Delivered",
    cls: "bg-emerald-600 hover:bg-emerald-700 text-white",
  },
  [DELIVERY_STATUS.OUT_FOR_DELIVERY]: {
    nextStatus: DELIVERY_STATUS.DELIVERED,
    label: "Mark Delivered",
    cls: "bg-emerald-600 hover:bg-emerald-700 text-white",
  },
};

export default function DeliveryAssignments() {
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [available, setAvailable] = useState([]);
  const [active, setActive] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyOrderId, setBusyOrderId] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [availRes, activeRes] = await Promise.all([
        deliveryService.listAvailable({ limit: 30 }),
        deliveryService.listMyDeliveries({ status: "ACTIVE", limit: 30 }),
      ]);
      setAvailable(availRes.data?.deliveries || []);
      setActive(activeRes.data?.deliveries || []);
    } catch (err) {
      setError(err?.message || "Failed to load delivery assignments");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAccept = async (orderId) => {
    if (busyOrderId) return;
    setBusyOrderId(orderId);
    try {
      await deliveryService.acceptDelivery(orderId);
      showToast(`Accepted delivery for ${orderId}`, "success");
      await loadData();
    } catch (err) {
      showToast(
        err?.message || "Order is no longer available for assignment",
        "error"
      );
      await loadData();
    } finally {
      setBusyOrderId(null);
    }
  };

  const handleProgress = async (orderId, nextStatus) => {
    if (busyOrderId) return;
    setBusyOrderId(orderId);
    try {
      await deliveryService.updateDeliveryStatus(orderId, nextStatus);
      showToast(
        `${orderId} updated to ${nextStatus.replace(/_/g, " ")}`,
        nextStatus === DELIVERY_STATUS.DELIVERED ? "success" : "info"
      );
      await loadData();
    } catch (err) {
      showToast(err?.message || "Failed to update delivery status", "error");
    } finally {
      setBusyOrderId(null);
    }
  };

  return (
    <DashboardLayout role={ROLES.DELIVERY_PARTNER}>
      <div className="space-y-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">
              Delivery Assignments
            </h1>
            <p className="text-sm text-slate-500">
              Accept ready restaurant pickups and advance your active deliveries.
            </p>
          </div>
          <button
            type="button"
            onClick={loadData}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-navy-800 transition"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh Queue
          </button>
        </div>

        {loading ? (
          <LoadingSpinner label="Loading available and active deliveries..." />
        ) : error ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">{error}</p>
            <button
              type="button"
              onClick={loadData}
              className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
            >
              Retry
            </button>
          </div>
        ) : (
          <>
            {/* Active Deliveries */}
            <section className="space-y-3">
              <h2 className="text-lg font-extrabold text-navy-900">
                My Active Deliveries ({active.length})
              </h2>
              {active.length === 0 ? (
                <EmptyState
                  icon={Bike}
                  title="No active deliveries"
                  description="Accept an available pickup below to begin delivering."
                />
              ) : (
                <div className="space-y-4">
                  {active.map((del) => {
                    const actionCfg = NEXT_ACTION_CONFIG[del.delivery_status];
                    const disabled = busyOrderId === del.order_id;
                    return (
                      <div
                        key={del.delivery_id || del.order_id}
                        className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card space-y-3"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <div className="flex flex-wrap items-center gap-2">
                              <h3 className="text-base font-extrabold text-navy-900">
                                {del.order_id}
                              </h3>
                              <StatusBadge status={del.delivery_status} />
                            </div>
                            <p className="text-xs text-slate-500 mt-0.5">
                              Assigned {formatDateTime(del.assigned_at)} •{" "}
                              {del.delivery_id}
                            </p>
                          </div>
                          <p className="text-base font-extrabold text-navy-900 tabular-nums">
                            {formatCurrency(del.total_amount)}{" "}
                            <span className="text-xs font-semibold text-slate-500">
                              ({del.payment_method})
                            </span>
                          </p>
                        </div>

                        <div className="grid sm:grid-cols-2 gap-3 text-xs">
                          <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-1">
                            <p className="font-bold text-navy-900 flex items-center gap-1.5">
                              <Store className="h-3.5 w-3.5 text-brand-500" />
                              Pickup: {del.restaurant_name}
                            </p>
                            <p className="text-slate-600">{del.pickup_address}</p>
                          </div>
                          <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-1">
                            <p className="font-bold text-navy-900 flex items-center gap-1.5">
                              <MapPin className="h-3.5 w-3.5 text-emerald-600" />
                              Drop-off: {del.customer_name}
                            </p>
                            <p className="text-slate-600">{del.delivery_address}</p>
                          </div>
                        </div>

                        <p className="text-xs text-slate-700 bg-brand-50/40 rounded-xl px-3.5 py-2 border border-brand-100">
                          {del.items_summary}
                        </p>

                        <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
                          <button
                            type="button"
                            onClick={() =>
                              navigate(`/delivery/orders/${del.order_id}`)
                            }
                            className="px-3.5 py-2 rounded-xl border border-slate-200 text-navy-800 hover:bg-slate-50 text-xs font-bold transition"
                          >
                            View Details
                          </button>
                          {actionCfg && (
                            <button
                              type="button"
                              disabled={disabled}
                              onClick={() =>
                                handleProgress(del.order_id, actionCfg.nextStatus)
                              }
                              className={`px-4 py-2 rounded-xl text-xs font-bold transition disabled:opacity-60 ${actionCfg.cls}`}
                            >
                              {disabled ? "Updating..." : actionCfg.label}
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>

            {/* Available Assignments */}
            <section className="space-y-3">
              <h2 className="text-lg font-extrabold text-navy-900">
                Available for Pickup ({available.length})
              </h2>
              {available.length === 0 ? (
                <EmptyState
                  icon={Package}
                  title="No unassigned pickups right now"
                  description="When a restaurant marks an order Ready for Pickup, it will appear here."
                />
              ) : (
                <div className="space-y-4">
                  {available.map((item) => {
                    const disabled = busyOrderId === item.order_id;
                    return (
                      <div
                        key={item.order_id}
                        className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card space-y-3"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <div className="flex flex-wrap items-center gap-2">
                              <h3 className="text-base font-extrabold text-navy-900">
                                {item.order_id}
                              </h3>
                              <StatusBadge status={DELIVERY_STATUS.AVAILABLE} />
                            </div>
                            <p className="text-xs text-slate-500 mt-0.5">
                              Ready since {formatDateTime(item.ready_at)}
                            </p>
                          </div>
                          <p className="text-base font-extrabold text-navy-900 tabular-nums">
                            {formatCurrency(item.total_amount)}
                          </p>
                        </div>

                        <div className="grid sm:grid-cols-2 gap-3 text-xs">
                          <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-1">
                            <p className="font-bold text-navy-900 flex items-center gap-1.5">
                              <Store className="h-3.5 w-3.5 text-brand-500" />
                              Pickup: {item.restaurant_name}
                            </p>
                            <p className="text-slate-600">{item.pickup_address}</p>
                          </div>
                          <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 space-y-1">
                            <p className="font-bold text-navy-900 flex items-center gap-1.5">
                              <MapPin className="h-3.5 w-3.5 text-slate-400" />
                              Drop Area
                            </p>
                            <p className="text-slate-600">{item.delivery_area}</p>
                          </div>
                        </div>

                        <p className="text-xs text-slate-700 bg-slate-50 rounded-xl px-3.5 py-2 border border-slate-100">
                          {item.items_summary} ({item.item_count} item
                          {item.item_count === 1 ? "" : "s"})
                        </p>

                        <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
                          <button
                            type="button"
                            onClick={() =>
                              navigate(`/delivery/orders/${item.order_id}`)
                            }
                            className="px-3.5 py-2 rounded-xl border border-slate-200 text-navy-800 hover:bg-slate-50 text-xs font-bold transition"
                          >
                            View Details
                          </button>
                          <button
                            type="button"
                            disabled={disabled}
                            onClick={() => handleAccept(item.order_id)}
                            className="px-4 py-2 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold transition disabled:opacity-60"
                          >
                            {disabled ? "Claiming..." : "Accept Delivery"}
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </DashboardLayout>
  );
}
