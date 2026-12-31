import { useCallback, useEffect, useState } from "react";
import { AlertCircle, ClipboardList, X } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import OrderCard from "../../components/OrderCard";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import StatusBadge from "../../components/StatusBadge";
import ConfirmationModal from "../../components/ConfirmationModal";
import { ORDER_STATUS, ROLES } from "../../utils/constants";
import restaurantService from "../../services/restaurantService";
import orderService from "../../services/orderService";
import { useToast } from "../../hooks/useToast";
import { formatCurrency, formatDateTime } from "../../utils/formatters";

export default function RestaurantOrders() {
  const { showToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [orders, setOrders] = useState([]);
  const [tab, setTab] = useState("incoming");
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [orderToReject, setOrderToReject] = useState(null);
  const [busyOrderId, setBusyOrderId] = useState(null);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await restaurantService.getOwnerOrders();
      setOrders(res.data?.orders || []);
    } catch (err) {
      if (err.status === 404) {
        setOrders([]);
      } else {
        setError(err.message || "Failed to load restaurant orders.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  const handleStatusUpdate = async (orderId, nextStatus) => {
    setBusyOrderId(orderId);
    try {
      await orderService.updateOrderStatus(orderId, nextStatus);
      showToast(
        `Order ${orderId} updated to ${nextStatus.replace(/_/g, " ")}`,
        nextStatus === ORDER_STATUS.REJECTED ? "warning" : "success"
      );
      await loadOrders();
    } catch (err) {
      showToast(err.message || "Failed to update order status", "error");
    } finally {
      setBusyOrderId(null);
    }
  };

  const incoming = orders.filter((o) =>
    [ORDER_STATUS.PENDING, ORDER_STATUS.PLACED].includes(o.order_status)
  );
  const inProgress = orders.filter((o) =>
    [
      ORDER_STATUS.ACCEPTED,
      ORDER_STATUS.PREPARING,
      ORDER_STATUS.READY_FOR_PICKUP,
      ORDER_STATUS.ASSIGNED,
      ORDER_STATUS.PICKED_UP,
      ORDER_STATUS.IN_TRANSIT,
      ORDER_STATUS.OUT_FOR_DELIVERY,
    ].includes(o.order_status)
  );
  const history = orders.filter((o) =>
    [
      ORDER_STATUS.DELIVERED,
      ORDER_STATUS.REJECTED,
      ORDER_STATUS.CANCELLED,
    ].includes(o.order_status)
  );

  const displayed =
    tab === "incoming" ? incoming : tab === "progress" ? inProgress : history;

  const renderActions = (order) => {
    const disabled = busyOrderId === order.order_id;
    switch (order.order_status) {
      case ORDER_STATUS.PENDING:
      case ORDER_STATUS.PLACED:
        return (
          <>
            <button
              type="button"
              disabled={disabled}
              onClick={() => handleStatusUpdate(order.order_id, ORDER_STATUS.ACCEPTED)}
              className="px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold disabled:opacity-60"
            >
              Accept
            </button>
            <button
              type="button"
              disabled={disabled}
              onClick={() => setOrderToReject(order)}
              className="px-3.5 py-1.5 rounded-xl border border-red-200 text-red-600 hover:bg-red-50 text-xs font-bold disabled:opacity-60"
            >
              Reject
            </button>
          </>
        );
      case ORDER_STATUS.ACCEPTED:
        return (
          <button
            type="button"
            disabled={disabled}
            onClick={() => handleStatusUpdate(order.order_id, ORDER_STATUS.PREPARING)}
            className="px-3.5 py-1.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold disabled:opacity-60"
          >
            Start Preparing
          </button>
        );
      case ORDER_STATUS.PREPARING:
        return (
          <button
            type="button"
            disabled={disabled}
            onClick={() =>
              handleStatusUpdate(order.order_id, ORDER_STATUS.READY_FOR_PICKUP)
            }
            className="px-3.5 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold disabled:opacity-60"
          >
            Mark Ready for Pickup
          </button>
        );
      default:
        return null;
    }
  };

  return (
    <DashboardLayout role={ROLES.RESTAURANT}>
      {loading ? (
        <LoadingSpinner label="Loading orders..." />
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
      ) : (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="text-2xl font-extrabold text-navy-900">
                Restaurant Orders
              </h1>
              <p className="text-sm text-slate-500">
                Accept incoming orders, update preparation status, and track completed meals.
              </p>
            </div>

            <div className="inline-flex bg-white p-1 rounded-xl border border-slate-200">
              <button
                type="button"
                onClick={() => setTab("incoming")}
                className={`px-3.5 py-2 rounded-lg text-xs font-bold transition ${
                  tab === "incoming"
                    ? "bg-brand-500 text-white"
                    : "text-slate-600 hover:text-navy-900"
                }`}
              >
                Incoming ({incoming.length})
              </button>
              <button
                type="button"
                onClick={() => setTab("progress")}
                className={`px-3.5 py-2 rounded-lg text-xs font-bold transition ${
                  tab === "progress"
                    ? "bg-brand-500 text-white"
                    : "text-slate-600 hover:text-navy-900"
                }`}
              >
                Active ({inProgress.length})
              </button>
              <button
                type="button"
                onClick={() => setTab("history")}
                className={`px-3.5 py-2 rounded-lg text-xs font-bold transition ${
                  tab === "history"
                    ? "bg-brand-500 text-white"
                    : "text-slate-600 hover:text-navy-900"
                }`}
              >
                History ({history.length})
              </button>
            </div>
          </div>

          {displayed.length === 0 ? (
            <EmptyState
              icon={ClipboardList}
              title="No orders in this queue"
              description="Orders matching this stage will appear here automatically."
            />
          ) : (
            <div className="space-y-4">
              {displayed.map((order) => (
                <OrderCard
                  key={order.order_id}
                  order={order}
                  subtitle={`Customer: ${order.customer_name || order.customer_id}${
                    order.delivery_partner_name
                      ? ` • Courier: ${order.delivery_partner_name} (${order.delivery_status || "ASSIGNED"})`
                      : order.order_status === ORDER_STATUS.READY_FOR_PICKUP
                      ? " • Awaiting courier pickup"
                      : ""
                  }`}
                  onViewDetails={() => setSelectedOrder(order)}
                  actions={renderActions(order)}
                />
              ))}
            </div>
          )}
        </div>
      )}

      {/* Order Details Modal */}
      {selectedOrder && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy-900/50 backdrop-blur-sm">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xl w-full max-w-lg p-6 space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-lg font-extrabold text-navy-900">
                    {selectedOrder.order_id}
                  </h2>
                  <StatusBadge status={selectedOrder.order_status} />
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  Placed {formatDateTime(selectedOrder.created_at)}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedOrder(null)}
                className="p-1 rounded-lg text-slate-400 hover:text-slate-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100 text-xs space-y-1">
              <p className="font-bold text-navy-900">
                Customer: {selectedOrder.customer_name || selectedOrder.customer_id}{" "}
                {selectedOrder.customer_phone ? `(${selectedOrder.customer_phone})` : ""}
              </p>
              <p className="text-slate-600">
                Address: {selectedOrder.delivery_address}
              </p>
              <p className="text-slate-600 pt-1">
                Delivery Dispatch:{" "}
                <span className="font-bold text-navy-900">
                  {selectedOrder.delivery_partner_name
                    ? `${selectedOrder.delivery_partner_name} (${selectedOrder.delivery_status || selectedOrder.order_status})`
                    : "Not yet assigned"}
                </span>
              </p>
            </div>

            <div className="space-y-2 text-sm">
              {selectedOrder.items.map((item) => (
                <div
                  key={item.menu_id}
                  className="flex justify-between border-b border-slate-100 pb-1.5"
                >
                  <span>
                    {item.quantity}x {item.food_name}
                  </span>
                  <span className="font-bold tabular-nums">
                    {formatCurrency(item.subtotal)}
                  </span>
                </div>
              ))}
              <div className="flex justify-between font-extrabold text-navy-900 pt-1">
                <span>Order Total</span>
                <span className="tabular-nums">
                  {formatCurrency(selectedOrder.total_amount)}
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      <ConfirmationModal
        isOpen={Boolean(orderToReject)}
        title="Reject this order?"
        message={
          orderToReject
            ? `Reject ${orderToReject.order_id} from ${orderToReject.customer_name || "customer"}?`
            : ""
        }
        confirmText="Reject Order"
        variant="danger"
        onCancel={() => setOrderToReject(null)}
        onConfirm={async () => {
          if (orderToReject) {
            const targetId = orderToReject.order_id;
            setOrderToReject(null);
            await handleStatusUpdate(targetId, ORDER_STATUS.REJECTED);
          }
        }}
      />
    </DashboardLayout>
  );
}
