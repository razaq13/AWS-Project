import { useCallback, useEffect, useState } from "react";
import { AlertCircle, ClipboardList, RefreshCw, X } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import SearchBar from "../../components/SearchBar";
import StatusBadge from "../../components/StatusBadge";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import { ORDER_STATUS, ROLES } from "../../utils/constants";
import adminService from "../../services/adminService";
import { formatCurrency, formatDateTime } from "../../utils/formatters";

const STATUS_OPTIONS = [
  "ALL",
  ORDER_STATUS.PENDING,
  ORDER_STATUS.ACCEPTED,
  ORDER_STATUS.PREPARING,
  ORDER_STATUS.READY_FOR_PICKUP,
  ORDER_STATUS.PICKED_UP,
  ORDER_STATUS.IN_TRANSIT,
  ORDER_STATUS.DELIVERED,
  ORDER_STATUS.CANCELLED,
  ORDER_STATUS.REJECTED,
];

export default function AdminOrders() {
  const [orders, setOrders] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedOrder, setSelectedOrder] = useState(null);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { limit: 50 };
      if (statusFilter !== "ALL") params.status = statusFilter;
      if (search.trim()) params.search = search.trim();
      const res = await adminService.listOrders(params);
      setOrders(res.data?.orders || []);
    } catch (err) {
      setError(err?.message || "Failed to load orders");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  return (
    <DashboardLayout role={ROLES.ADMIN}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">
              Platform Orders Monitoring
            </h1>
            <p className="text-sm text-slate-500">
              Audit order progress, delivery assignments, and completion states (read-only governance).
            </p>
          </div>
          <button
            type="button"
            onClick={loadOrders}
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
            placeholder="Search by order ID, customer, or restaurant..."
          />
          <div className="flex flex-wrap gap-2">
            {STATUS_OPTIONS.map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={`px-3 py-1.5 rounded-full text-xs font-bold border transition ${
                  statusFilter === st
                    ? "bg-navy-900 text-white border-navy-900"
                    : "bg-white text-slate-600 border-slate-200"
                }`}
              >
                {st === "ALL" ? "All Statuses" : st.replace(/_/g, " ")}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <LoadingSpinner label="Loading platform orders..." />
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
        ) : orders.length === 0 ? (
          <EmptyState
            icon={ClipboardList}
            title="No matching orders"
            description="No orders match the selected filters."
          />
        ) : (
          <div className="bg-white border border-slate-200/80 rounded-2xl shadow-card overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-xs uppercase tracking-wider text-slate-400">
                  <th className="py-3.5 px-4">Order ID</th>
                  <th className="py-3.5 px-4">Customer</th>
                  <th className="py-3.5 px-4">Restaurant</th>
                  <th className="py-3.5 px-4">Amount</th>
                  <th className="py-3.5 px-4">Order Status</th>
                  <th className="py-3.5 px-4">Delivery</th>
                  <th className="py-3.5 px-4 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {orders.map((order) => (
                  <tr key={order.order_id} className="hover:bg-slate-50/70">
                    <td className="py-3.5 px-4 font-bold text-navy-900">
                      {order.order_id}
                    </td>
                    <td className="py-3.5 px-4 text-xs text-slate-700">
                      {order.customer_name}
                    </td>
                    <td className="py-3.5 px-4 text-xs text-slate-700">
                      {order.restaurant_name}
                    </td>
                    <td className="py-3.5 px-4 font-bold text-navy-900 tabular-nums">
                      {formatCurrency(order.total_amount)}
                    </td>
                    <td className="py-3.5 px-4">
                      <StatusBadge status={order.order_status} />
                    </td>
                    <td className="py-3.5 px-4 text-xs text-slate-600">
                      {order.delivery_partner_name
                        ? `${order.delivery_partner_name} (${order.delivery_status || "ASSIGNED"})`
                        : "Unassigned"}
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedOrder(order)}
                        className="px-3 py-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-xs font-bold text-navy-800"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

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
                  Created {formatDateTime(selectedOrder.created_at)}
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
              <p>
                <span className="font-bold">Customer:</span>{" "}
                {selectedOrder.customer_name}
              </p>
              <p>
                <span className="font-bold">Restaurant:</span>{" "}
                {selectedOrder.restaurant_name}
              </p>
              <p>
                <span className="font-bold">Courier:</span>{" "}
                {selectedOrder.delivery_partner_name || "Not assigned"} (
                {selectedOrder.delivery_status || selectedOrder.order_status})
              </p>
            </div>

            <ul className="divide-y divide-slate-100 text-xs">
              {(selectedOrder.items || []).map((item) => (
                <li
                  key={item.menu_id}
                  className="py-2 flex justify-between text-slate-700"
                >
                  <span>
                    {item.quantity}x {item.food_name}
                  </span>
                  <span className="font-bold tabular-nums">
                    {formatCurrency(
                      item.line_total ?? item.subtotal ?? item.unit_price * item.quantity
                    )}
                  </span>
                </li>
              ))}
            </ul>

            <div className="pt-2 border-t border-slate-100 space-y-2">
              <div className="flex justify-between text-sm font-extrabold text-navy-900">
                <span>
                  Total ({selectedOrder.payment_method} • {selectedOrder.payment_status})
                </span>
                <span className="tabular-nums">
                  {formatCurrency(selectedOrder.total_amount)}
                </span>
              </div>
              {selectedOrder.gateway_payment_id && (
                <p className="text-[11px] text-slate-500 font-mono">
                  Gateway Ref: {selectedOrder.gateway_payment_id}
                </p>
              )}
              {selectedOrder.settlement && (
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 text-[11px] space-y-1">
                  <p className="font-bold text-navy-900 uppercase tracking-wider">
                    Marketplace Settlement Split ({selectedOrder.settlement.destination_account})
                  </p>
                  <div className="flex justify-between text-slate-600">
                    <span>Restaurant Payout</span>
                    <span className="font-bold text-navy-900 tabular-nums">
                      {formatCurrency(selectedOrder.settlement.restaurant_payout)}
                    </span>
                  </div>
                  <div className="flex justify-between text-slate-600">
                    <span>
                      Platform Commission (
                      {Math.round((selectedOrder.settlement.platform_commission_rate || 0) * 100)}
                      %)
                    </span>
                    <span className="font-bold text-navy-900 tabular-nums">
                      {formatCurrency(selectedOrder.settlement.platform_commission)}
                    </span>
                  </div>
                  <div className="flex justify-between text-slate-600">
                    <span>Delivery Partner Payout</span>
                    <span className="font-bold text-navy-900 tabular-nums">
                      {formatCurrency(selectedOrder.settlement.delivery_partner_payout)}
                    </span>
                  </div>
                  <p className="text-slate-500 pt-1 border-t border-slate-200/70">
                    Status: <span className="font-bold">{selectedOrder.settlement.settlement_status}</span>
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
