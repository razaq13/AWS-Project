import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  MapPin,
  Receipt,
  Store,
} from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import LoadingSpinner from "../../components/LoadingSpinner";
import StatusBadge from "../../components/StatusBadge";
import { ROLES } from "../../utils/constants";
import orderService from "../../services/orderService";
import { formatCurrency, formatDateTime } from "../../utils/formatters";

export default function OrderConfirmationPage() {
  const { orderId } = useParams();
  const location = useLocation();
  const [order, setOrder] = useState(location.state?.order || null);
  const [loading, setLoading] = useState(!location.state?.order);
  const [error, setError] = useState("");

  useEffect(() => {
    if (order && order.order_id === orderId) {
      setLoading(false);
      return;
    }
    let mounted = true;
    setLoading(true);
    setError("");
    orderService
      .getOrder(orderId)
      .then((res) => {
        if (mounted) setOrder(res.data?.order || null);
      })
      .catch((err) => {
        if (mounted) setError(err?.message || "Could not load order confirmation");
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [orderId, order]);

  return (
    <DashboardLayout role={ROLES.CUSTOMER}>
      {loading ? (
        <LoadingSpinner label="Loading your order confirmation..." />
      ) : error || !order ? (
        <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
          <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
          <p className="text-sm font-semibold text-red-800">
            {error || "Order not found"}
          </p>
          <Link
            to="/customer/orders"
            className="inline-block px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
          >
            Go to My Orders
          </Link>
        </div>
      ) : (
        <div className="max-w-3xl mx-auto space-y-6">
          <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-6 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-start gap-4">
              <div className="h-12 w-12 rounded-2xl bg-emerald-500 text-white flex items-center justify-center shrink-0">
                <CheckCircle2 className="h-7 w-7" />
              </div>
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-emerald-700">
                  Order Confirmed &amp; Saved
                </p>
                <h1 className="text-2xl font-extrabold text-navy-900 mt-0.5">
                  Thank you for ordering!
                </h1>
                <p className="text-sm text-emerald-900/80 mt-1">
                  Order <span className="font-bold">{order.order_id}</span> was placed on{" "}
                  {formatDateTime(order.created_at)}.
                </p>
              </div>
            </div>
            <StatusBadge status={order.order_status} />
          </div>

          <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-card space-y-5">
            <div className="grid sm:grid-cols-2 gap-4 pb-4 border-b border-slate-100">
              <div className="flex items-start gap-3">
                <Store className="h-5 w-5 text-brand-500 shrink-0 mt-0.5" />
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Restaurant
                  </p>
                  <p className="text-sm font-bold text-navy-900">
                    {order.restaurant_name || order.restaurant_id}
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-3">
                <MapPin className="h-5 w-5 text-brand-500 shrink-0 mt-0.5" />
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Delivery Address
                  </p>
                  <p className="text-sm font-semibold text-navy-900">
                    {order.delivery_address}
                  </p>
                </div>
              </div>
            </div>

            <div>
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-3 flex items-center gap-1.5">
                <Receipt className="h-3.5 w-3.5" />
                Ordered Items
              </h2>
              <ul className="divide-y divide-slate-100">
                {(order.items || []).map((item) => (
                  <li
                    key={item.menu_id}
                    className="py-2.5 flex items-center justify-between text-sm"
                  >
                    <span className="text-slate-700">
                      <span className="font-bold text-navy-900">
                        {item.quantity}x
                      </span>{" "}
                      {item.food_name}
                    </span>
                    <span className="font-semibold text-navy-900 tabular-nums">
                      {formatCurrency(
                        item.line_total ?? item.unit_price * item.quantity
                      )}
                    </span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="space-y-2 pt-4 border-t border-slate-100 text-sm">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal</span>
                <span className="tabular-nums font-semibold">
                  {formatCurrency(order.subtotal)}
                </span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>Delivery Fee</span>
                <span className="tabular-nums font-semibold">
                  {formatCurrency(order.delivery_fee)}
                </span>
              </div>
              {Number(order.tax_amount || 0) > 0 && (
                <div className="flex justify-between text-slate-600">
                  <span>Taxes</span>
                  <span className="tabular-nums font-semibold">
                    {formatCurrency(order.tax_amount)}
                  </span>
                </div>
              )}
              <div className="flex justify-between text-base font-extrabold text-navy-900 pt-2 border-t border-slate-100">
                <span>Final Amount ({order.payment_method})</span>
                <span className="tabular-nums text-brand-600">
                  {formatCurrency(order.total_amount)}
                </span>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 text-xs">
                <span className="font-semibold text-slate-500">Payment Status</span>
                <span
                  className={`px-2.5 py-1 rounded-full font-bold ${
                    order.payment_status === "PAID"
                      ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                      : order.payment_status === "FAILED" ||
                        order.payment_status === "CANCELLED"
                      ? "bg-red-50 text-red-700 border border-red-200"
                      : "bg-amber-50 text-amber-800 border border-amber-200"
                  }`}
                >
                  {order.payment_status === "PAID"
                    ? "Payment Done (Verified)"
                    : order.payment_status === "AWAITING_UPI_APPROVAL"
                    ? "Awaiting UPI Approval"
                    : order.payment_status === "PAYMENT_PENDING"
                    ? "Payment Pending"
                    : order.payment_method === "COD" && order.payment_status === "PENDING"
                    ? "Pay on Delivery (COD)"
                    : order.payment_status}
                </span>
              </div>
              {order.upi_vpa_masked && (
                <div className="flex justify-between text-xs text-slate-500">
                  <span>UPI ID</span>
                  <span className="font-mono font-semibold text-navy-800">
                    {order.upi_vpa_masked}
                  </span>
                </div>
              )}
              {order.gateway_payment_id && (
                <div className="flex justify-between text-xs text-slate-500">
                  <span>Transaction ID</span>
                  <span className="font-mono font-semibold text-navy-800">
                    {order.gateway_payment_id}
                  </span>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Link
                to={`/customer/orders/${order.order_id}`}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition shadow-sm"
              >
                Track Order Details <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/customer/orders"
                className="px-5 py-2.5 rounded-xl border border-slate-200 text-navy-800 hover:bg-slate-50 text-sm font-bold transition"
              >
                View My Orders
              </Link>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
