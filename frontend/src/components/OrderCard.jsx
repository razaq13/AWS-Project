import { MapPin, Receipt } from "lucide-react";
import StatusBadge from "./StatusBadge";
import { formatCurrency, formatDateTime } from "../utils/formatters";

export default function OrderCard({
  order,
  subtitle,
  actions,
  onViewDetails,
}) {
  const itemSummary = order.items
    .map((item) => `${item.quantity}x ${item.food_name}`)
    .join(", ");

  return (
    <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card hover:shadow-soft transition">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <div className="h-10 w-10 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center shrink-0">
            <Receipt className="h-5 w-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-bold text-navy-900">{order.order_id}</h3>
              <StatusBadge status={order.order_status} />
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              {subtitle || order.restaurant_name} • {formatDateTime(order.created_at)}
            </p>
          </div>
        </div>

        <div className="text-right">
          <p className="text-base font-extrabold text-navy-900 tabular-nums">
            {formatCurrency(order.total_amount)}
          </p>
          <p className="text-[11px] font-medium text-slate-500">
            {order.payment_method} •{" "}
            {order.payment_status === "PAID"
              ? "Payment Done"
              : order.payment_status === "AWAITING_UPI_APPROVAL"
              ? "Awaiting UPI Approval"
              : order.payment_status === "PAYMENT_PENDING"
              ? "Payment Pending"
              : order.payment_status}
          </p>
        </div>
      </div>

      <p className="mt-3 text-sm text-slate-700 bg-slate-50 rounded-xl px-3.5 py-2.5 border border-slate-100">
        {itemSummary}
      </p>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-500">
        <span className="inline-flex items-center gap-1.5 max-w-md truncate">
          <MapPin className="h-3.5 w-3.5 text-slate-400 shrink-0" />
          <span className="truncate">{order.delivery_address}</span>
        </span>

        <div className="flex flex-wrap items-center gap-2">
          {onViewDetails && (
            <button
              type="button"
              onClick={onViewDetails}
              className="px-3.5 py-1.5 rounded-xl border border-slate-200 text-navy-800 hover:bg-slate-50 text-xs font-semibold transition"
            >
              View Details
            </button>
          )}
          {actions}
        </div>
      </div>
    </div>
  );
}
