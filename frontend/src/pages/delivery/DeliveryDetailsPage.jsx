import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  Check,
  Clock,
  MapPin,
  Phone,
  RefreshCw,
  Store,
  Truck,
} from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import LoadingSpinner from "../../components/LoadingSpinner";
import StatusBadge from "../../components/StatusBadge";
import { DELIVERY_STATUS, ROLES } from "../../utils/constants";
import deliveryService from "../../services/deliveryService";
import { useToast } from "../../hooks/useToast";
import { formatCurrency, formatDateTime } from "../../utils/formatters";

const DELIVERY_STEPS = [
  { key: DELIVERY_STATUS.ASSIGNED, label: "Delivery Assigned", desc: "Claimed by delivery partner" },
  { key: DELIVERY_STATUS.PICKED_UP, label: "Picked Up", desc: "Collected from restaurant" },
  { key: DELIVERY_STATUS.IN_TRANSIT, label: "In Transit", desc: "On the way to customer" },
  { key: DELIVERY_STATUS.DELIVERED, label: "Delivered", desc: "Handed over to customer" },
];

const STATUS_STEP_INDEX = {
  [DELIVERY_STATUS.AVAILABLE]: -1,
  [DELIVERY_STATUS.ASSIGNED]: 0,
  [DELIVERY_STATUS.PICKED_UP]: 1,
  [DELIVERY_STATUS.IN_TRANSIT]: 2,
  [DELIVERY_STATUS.OUT_FOR_DELIVERY]: 2,
  [DELIVERY_STATUS.DELIVERED]: 3,
};

const ACTION_BY_STATUS = {
  [DELIVERY_STATUS.ASSIGNED]: {
    status: DELIVERY_STATUS.PICKED_UP,
    label: "Mark Picked Up",
    cls: "bg-brand-500 hover:bg-brand-600 text-white",
  },
  [DELIVERY_STATUS.PICKED_UP]: {
    status: DELIVERY_STATUS.IN_TRANSIT,
    label: "Mark In Transit",
    cls: "bg-blue-600 hover:bg-blue-700 text-white",
  },
  [DELIVERY_STATUS.IN_TRANSIT]: {
    status: DELIVERY_STATUS.DELIVERED,
    label: "Mark Delivered",
    cls: "bg-emerald-600 hover:bg-emerald-700 text-white",
  },
  [DELIVERY_STATUS.OUT_FOR_DELIVERY]: {
    status: DELIVERY_STATUS.DELIVERED,
    label: "Mark Delivered",
    cls: "bg-emerald-600 hover:bg-emerald-700 text-white",
  },
};

export default function DeliveryDetailsPage() {
  const { orderId } = useParams();
  const { showToast } = useToast();

  const [delivery, setDelivery] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const loadDetail = useCallback(async () => {
    setError("");
    try {
      const res = await deliveryService.getDeliveryDetails(orderId);
      setDelivery(res.data?.delivery || null);
    } catch (err) {
      setError(err?.message || "Failed to load delivery details");
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  useEffect(() => {
    setLoading(true);
    loadDetail();
  }, [loadDetail]);

  const handleAccept = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const res = await deliveryService.acceptDelivery(orderId);
      setDelivery(res.data?.delivery || null);
      showToast(`Accepted delivery for ${orderId}`, "success");
    } catch (err) {
      showToast(err?.message || "Could not accept assignment", "error");
      await loadDetail();
    } finally {
      setBusy(false);
    }
  };

  const handleTransition = async (nextStatus) => {
    if (busy) return;
    setBusy(true);
    try {
      const res = await deliveryService.updateDeliveryStatus(orderId, nextStatus);
      setDelivery(res.data?.delivery || null);
      showToast(
        `Delivery marked ${nextStatus.replace(/_/g, " ")}`,
        nextStatus === DELIVERY_STATUS.DELIVERED ? "success" : "info"
      );
    } catch (err) {
      showToast(err?.message || "Invalid status transition", "error");
      await loadDetail();
    } finally {
      setBusy(false);
    }
  };

  const currentIdx = delivery
    ? STATUS_STEP_INDEX[delivery.delivery_status] ?? 0
    : -1;
  const nextAction = delivery ? ACTION_BY_STATUS[delivery.delivery_status] : null;
  const canAccept =
    delivery?.delivery_status === DELIVERY_STATUS.AVAILABLE &&
    (delivery.allowed_next_statuses || []).includes(DELIVERY_STATUS.ASSIGNED);

  return (
    <DashboardLayout role={ROLES.DELIVERY_PARTNER}>
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            to="/delivery/assignments"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-navy-900"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Assignments
          </Link>

          <button
            type="button"
            onClick={loadDetail}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-navy-800 transition"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>

        {loading ? (
          <LoadingSpinner label="Loading delivery details..." />
        ) : error || !delivery ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">
              {error || "Delivery details not found"}
            </p>
            <Link
              to="/delivery/assignments"
              className="inline-block px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
            >
              Return to Assignments
            </Link>
          </div>
        ) : (
          <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-card space-y-6">
            <div className="flex flex-wrap items-start justify-between gap-4 pb-5 border-b border-slate-100">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-brand-600">
                  Delivery Dispatch
                </p>
                <h1 className="text-2xl font-extrabold text-navy-900 mt-1">
                  {delivery.order_id}{" "}
                  {delivery.delivery_id ? `• ${delivery.delivery_id}` : ""}
                </h1>
                <p className="text-xs text-slate-500 mt-1">
                  {delivery.assigned_at
                    ? `Assigned ${formatDateTime(delivery.assigned_at)}`
                    : `Ready since ${formatDateTime(delivery.ready_at)}`}
                </p>
              </div>
              <div className="flex items-center gap-3">
                <StatusBadge status={delivery.delivery_status} />
                {canAccept && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={handleAccept}
                    className="px-4 py-2 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold disabled:opacity-60"
                  >
                    {busy ? "Accepting..." : "Accept Delivery"}
                  </button>
                )}
                {nextAction &&
                  (delivery.allowed_next_statuses || []).includes(
                    nextAction.status
                  ) && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleTransition(nextAction.status)}
                      className={`px-4 py-2 rounded-xl text-xs font-bold disabled:opacity-60 ${nextAction.cls}`}
                    >
                      {busy ? "Updating..." : nextAction.label}
                    </button>
                  )}
              </div>
            </div>

            {/* Pickup & Customer Drop-off */}
            <div className="grid sm:grid-cols-2 gap-4">
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 space-y-1.5">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                  <Store className="h-3.5 w-3.5 text-brand-500" />
                  Restaurant Pickup
                </p>
                <p className="text-sm font-bold text-navy-900">
                  {delivery.restaurant_name}
                </p>
                <p className="text-xs text-slate-600">
                  {delivery.pickup_address}
                </p>
              </div>

              <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 space-y-1.5">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                  <MapPin className="h-3.5 w-3.5 text-emerald-600" />
                  Customer Delivery
                </p>
                {delivery.delivery_status === DELIVERY_STATUS.AVAILABLE ? (
                  <>
                    <p className="text-sm font-bold text-navy-900">
                      {delivery.delivery_area}
                    </p>
                    <p className="text-xs text-slate-500">
                      Accept assignment to reveal customer name, contact, and full street address.
                    </p>
                  </>
                ) : (
                  <>
                    <p className="text-sm font-bold text-navy-900">
                      {delivery.customer_name}
                    </p>
                    <p className="text-xs text-slate-600">
                      {delivery.delivery_address}
                    </p>
                    {delivery.customer_phone && (
                      <p className="text-xs font-semibold text-navy-800 flex items-center gap-1 pt-0.5">
                        <Phone className="h-3 w-3 text-brand-500" />
                        {delivery.customer_phone}
                      </p>
                    )}
                  </>
                )}
              </div>
            </div>

            {/* Progress Timeline */}
            <div className="space-y-3">
              <h2 className="text-sm font-extrabold text-navy-900 flex items-center gap-2">
                <Truck className="h-4 w-4 text-brand-500" />
                Delivery Progress Timeline
              </h2>
              <div className="space-y-3">
                {DELIVERY_STEPS.map((step, idx) => {
                  const isCompleted =
                    idx < currentIdx ||
                    delivery.delivery_status === DELIVERY_STATUS.DELIVERED;
                  const isCurrent =
                    idx === currentIdx &&
                    delivery.delivery_status !== DELIVERY_STATUS.DELIVERED;
                  return (
                    <div key={step.key} className="flex items-start gap-3">
                      <div
                        className={`h-7 w-7 rounded-full flex items-center justify-center text-xs font-bold border-2 shrink-0 ${
                          isCompleted
                            ? "bg-emerald-500 border-emerald-500 text-white"
                            : isCurrent
                            ? "bg-brand-500 border-brand-500 text-white"
                            : "bg-white border-slate-200 text-slate-400"
                        }`}
                      >
                        {isCompleted ? <Check className="h-3.5 w-3.5" /> : idx + 1}
                      </div>
                      <div>
                        <p
                          className={`text-sm font-bold ${
                            isCompleted || isCurrent
                              ? "text-navy-900"
                              : "text-slate-400"
                          }`}
                        >
                          {step.label}
                        </p>
                        <p className="text-xs text-slate-500">{step.desc}</p>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Order Items & History */}
            <div className="grid sm:grid-cols-2 gap-4 pt-4 border-t border-slate-100">
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 space-y-2">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Order Items ({delivery.payment_method})
                </p>
                {Array.isArray(delivery.items) && delivery.items.length > 0 ? (
                  <ul className="space-y-1 text-xs text-slate-700">
                    {delivery.items.map((item) => (
                      <li
                        key={item.menu_id}
                        className="flex justify-between gap-2"
                      >
                        <span>
                          {item.quantity}x {item.food_name}
                        </span>
                        <span className="font-semibold tabular-nums">
                          {formatCurrency(
                            item.line_total ?? item.subtotal ?? item.unit_price * item.quantity
                          )}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-slate-600">
                    {delivery.items_summary}
                  </p>
                )}
                <div className="pt-2 border-t border-slate-200 flex justify-between text-sm font-extrabold text-navy-900">
                  <span>Order Total</span>
                  <span className="tabular-nums">
                    {formatCurrency(delivery.total_amount)}
                  </span>
                </div>
              </div>

              <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 space-y-2">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5" />
                  Recorded Status History
                </p>
                {Array.isArray(delivery.status_history) &&
                delivery.status_history.length > 0 ? (
                  <ul className="space-y-1.5 text-xs">
                    {delivery.status_history.map((entry, idx) => (
                      <li
                        key={`${entry.status}-${idx}`}
                        className="flex justify-between gap-2 text-slate-700"
                      >
                        <span className="font-bold text-navy-900">
                          {entry.status.replace(/_/g, " ")}
                        </span>
                        <span className="text-slate-500">
                          {formatDateTime(entry.timestamp)}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-slate-500">
                    Waiting for partner assignment.
                  </p>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
