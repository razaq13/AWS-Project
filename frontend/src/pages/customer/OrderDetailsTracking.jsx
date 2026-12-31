import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft, RefreshCw, XCircle } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import OrderTracker from "../../components/OrderTracker";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import ConfirmationModal from "../../components/ConfirmationModal";
import { ORDER_STATUS, ROLES } from "../../utils/constants";
import { useToast } from "../../hooks/useToast";
import orderService from "../../services/orderService";

const TERMINAL_STATUSES = [
  ORDER_STATUS.DELIVERED,
  ORDER_STATUS.REJECTED,
  ORDER_STATUS.CANCELLED,
];

export default function OrderDetailsTracking() {
  const { orderId } = useParams();
  const { showToast } = useToast();

  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  const loadOrder = useCallback(async () => {
    setError("");
    try {
      const res = await orderService.getOrder(orderId);
      setOrder(res.data?.order || null);
    } catch (err) {
      setError(err?.message || "Order could not be loaded");
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  useEffect(() => {
    setLoading(true);
    loadOrder();
  }, [loadOrder]);

  useEffect(() => {
    if (!order || TERMINAL_STATUSES.includes(order.order_status)) return;
    const timer = setInterval(loadOrder, 15000);
    return () => clearInterval(timer);
  }, [order, loadOrder]);

  const handleCancelOrder = async () => {
    if (!order || cancelling) return;
    setCancelling(true);
    try {
      await orderService.updateOrderStatus(
        order.order_id,
        ORDER_STATUS.CANCELLED,
        "Cancelled by customer"
      );
      showToast(`Order ${order.order_id} cancelled`, "info");
      setConfirmCancel(false);
      await loadOrder();
    } catch (err) {
      showToast(err?.message || "Could not cancel order", "error");
    } finally {
      setCancelling(false);
    }
  };

  return (
    <DashboardLayout role={ROLES.CUSTOMER}>
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            to="/customer/orders"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-navy-900"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to My Orders
          </Link>

          {order && (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={loadOrder}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-navy-800 transition"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh Status
              </button>
              {[ORDER_STATUS.PENDING, ORDER_STATUS.PLACED].includes(
                order.order_status
              ) && (
                <button
                  type="button"
                  onClick={() => setConfirmCancel(true)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-red-200 text-red-600 hover:bg-red-50 text-xs font-bold transition"
                >
                  <XCircle className="h-3.5 w-3.5" />
                  Cancel Order
                </button>
              )}
            </div>
          )}
        </div>

        {loading ? (
          <LoadingSpinner label="Loading order details..." />
        ) : error ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">{error}</p>
            <Link
              to="/customer/orders"
              className="inline-block px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
            >
              Return to My Orders
            </Link>
          </div>
        ) : !order ? (
          <EmptyState
            title="Order not found"
            description="We could not locate this order ID under your customer account."
            action={
              <Link
                to="/customer/orders"
                className="px-5 py-2.5 rounded-xl bg-brand-500 text-white text-sm font-bold"
              >
                View My Orders
              </Link>
            }
          />
        ) : (
          <OrderTracker order={order} />
        )}
      </div>

      <ConfirmationModal
        isOpen={confirmCancel}
        title="Cancel this order?"
        message="Pending orders can be cancelled before the restaurant accepts them. Proceed?"
        confirmText={cancelling ? "Cancelling..." : "Cancel Order"}
        variant="danger"
        onCancel={() => !cancelling && setConfirmCancel(false)}
        onConfirm={handleCancelOrder}
      />
    </DashboardLayout>
  );
}
