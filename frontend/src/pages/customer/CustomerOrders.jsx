import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertCircle, Package, RefreshCw } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import OrderCard from "../../components/OrderCard";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import ConfirmationModal from "../../components/ConfirmationModal";
import { ORDER_STATUS, ROLES } from "../../utils/constants";
import { useToast } from "../../hooks/useToast";
import orderService from "../../services/orderService";

const TABS = [
  { id: "ALL", label: "All Orders" },
  { id: "ACTIVE", label: "Active" },
  { id: "DELIVERED", label: "Delivered" },
  { id: "CLOSED", label: "Cancelled / Rejected" },
];

export default function CustomerOrders() {
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [orders, setOrders] = useState([]);
  const [nextCursor, setNextCursor] = useState(null);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("ALL");
  const [orderToCancel, setOrderToCancel] = useState(null);
  const [cancelling, setCancelling] = useState(false);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await orderService.getMyOrders({ limit: 20 });
      setOrders(res.data?.orders || []);
      setNextCursor(res.data?.next_cursor || null);
      setHasMore(Boolean(res.data?.has_more));
    } catch (err) {
      setError(err?.message || "Failed to load your orders");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  const handleLoadMore = async () => {
    if (!nextCursor || loadingMore) return;
    setLoadingMore(true);
    try {
      const res = await orderService.getMyOrders({
        limit: 20,
        cursor: nextCursor,
      });
      setOrders((prev) => [...prev, ...(res.data?.orders || [])]);
      setNextCursor(res.data?.next_cursor || null);
      setHasMore(Boolean(res.data?.has_more));
    } catch (err) {
      showToast(err?.message || "Could not load older orders", "error");
    } finally {
      setLoadingMore(false);
    }
  };

  const handleConfirmCancel = async () => {
    if (!orderToCancel || cancelling) return;
    setCancelling(true);
    try {
      await orderService.updateOrderStatus(
        orderToCancel.order_id,
        ORDER_STATUS.CANCELLED,
        "Cancelled by customer"
      );
      showToast(`Order ${orderToCancel.order_id} cancelled`, "info");
      setOrderToCancel(null);
      await loadOrders();
    } catch (err) {
      showToast(err?.message || "Unable to cancel this order", "error");
    } finally {
      setCancelling(false);
    }
  };

  const filtered = orders.filter((order) => {
    if (tab === "ACTIVE") {
      return ![
        ORDER_STATUS.DELIVERED,
        ORDER_STATUS.CANCELLED,
        ORDER_STATUS.REJECTED,
      ].includes(order.order_status);
    }
    if (tab === "DELIVERED") {
      return order.order_status === ORDER_STATUS.DELIVERED;
    }
    if (tab === "CLOSED") {
      return [ORDER_STATUS.CANCELLED, ORDER_STATUS.REJECTED].includes(
        order.order_status
      );
    }
    return true;
  });

  return (
    <DashboardLayout role={ROLES.CUSTOMER}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">My Orders</h1>
            <p className="text-sm text-slate-500">
              Track current orders, cancel pending orders, and inspect past receipts.
            </p>
          </div>
          <button
            type="button"
            onClick={loadOrders}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-navy-800 hover:bg-slate-50 text-xs font-bold transition"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>

        <div className="flex flex-wrap gap-2">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`px-4 py-2 rounded-full text-xs font-bold border transition ${
                tab === t.id
                  ? "bg-navy-900 text-white border-navy-900"
                  : "bg-white text-slate-600 border-slate-200 hover:border-slate-300"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {loading ? (
          <LoadingSpinner label="Loading your orders..." />
        ) : error ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">{error}</p>
            <button
              type="button"
              onClick={loadOrders}
              className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
            >
              Retry
            </button>
          </div>
        ) : filtered.length === 0 ? (
          <EmptyState
            icon={Package}
            title="No matching orders"
            description={
              orders.length === 0
                ? "Place your first order from any partner restaurant to see it here."
                : "Try selecting another order status filter."
            }
            action={
              orders.length === 0 ? (
                <Link
                  to="/customer/restaurants"
                  className="px-5 py-2.5 rounded-xl bg-brand-500 text-white text-sm font-bold"
                >
                  Browse Restaurants
                </Link>
              ) : null
            }
          />
        ) : (
          <div className="space-y-4">
            {filtered.map((order) => (
              <OrderCard
                key={order.order_id}
                order={order}
                onViewDetails={() =>
                  navigate(`/customer/orders/${order.order_id}`)
                }
                actions={
                  <div className="flex items-center gap-2">
                    {[ORDER_STATUS.PENDING, ORDER_STATUS.PLACED].includes(
                      order.order_status
                    ) && (
                      <button
                        type="button"
                        onClick={() => setOrderToCancel(order)}
                        className="px-3.5 py-1.5 rounded-xl border border-red-200 text-red-600 hover:bg-red-50 text-xs font-semibold transition"
                      >
                        Cancel Order
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() =>
                        navigate(`/customer/orders/${order.order_id}`)
                      }
                      className="px-3.5 py-1.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold transition"
                    >
                      Track Order
                    </button>
                  </div>
                }
              />
            ))}

            {hasMore && (
              <div className="text-center pt-2">
                <button
                  type="button"
                  disabled={loadingMore}
                  onClick={handleLoadMore}
                  className="px-5 py-2.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-navy-900 disabled:opacity-50"
                >
                  {loadingMore ? "Loading more..." : "Load Older Orders"}
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      <ConfirmationModal
        isOpen={Boolean(orderToCancel)}
        title="Cancel this order?"
        message={
          orderToCancel
            ? `Order ${orderToCancel.order_id} has not been accepted by the restaurant yet. Cancel it now?`
            : ""
        }
        confirmText={cancelling ? "Cancelling..." : "Cancel Order"}
        variant="danger"
        onCancel={() => !cancelling && setOrderToCancel(null)}
        onConfirm={handleConfirmCancel}
      />
    </DashboardLayout>
  );
}
