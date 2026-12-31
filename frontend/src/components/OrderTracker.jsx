import { Check, Info, Truck } from "lucide-react";
import { ORDER_STATUS, TRACKING_STEPS } from "../utils/constants";
import StatusBadge from "./StatusBadge";
import { formatCurrency } from "../utils/formatters";

const STATUS_INDEX_MAP = {
  [ORDER_STATUS.PENDING]: 0,
  [ORDER_STATUS.PLACED]: 0,
  [ORDER_STATUS.ACCEPTED]: 1,
  [ORDER_STATUS.PREPARING]: 2,
  [ORDER_STATUS.READY_FOR_PICKUP]: 3,
  [ORDER_STATUS.ASSIGNED]: 3,
  [ORDER_STATUS.PICKED_UP]: 4,
  [ORDER_STATUS.IN_TRANSIT]: 5,
  [ORDER_STATUS.OUT_FOR_DELIVERY]: 5,
  [ORDER_STATUS.DELIVERED]: 6,
};

export default function OrderTracker({ order }) {
  const isClosedNegative =
    order.order_status === ORDER_STATUS.CANCELLED ||
    order.order_status === ORDER_STATUS.REJECTED;

  const activeIndex = STATUS_INDEX_MAP[order.order_status] ?? 0;

  return (
    <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-card">
      <div className="flex flex-wrap items-start justify-between gap-4 pb-5 border-b border-slate-100">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-brand-600">
            Order Status Tracking
          </p>
          <h2 className="text-xl font-extrabold text-navy-900 mt-1">
            {order.order_id} • {order.restaurant_name}
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Delivery to: {order.delivery_address}
          </p>
        </div>
        <StatusBadge status={order.order_status} />
      </div>

      {isClosedNegative ? (
        <div className="my-6 p-4 rounded-xl bg-red-50 border border-red-200 text-red-800 text-sm font-medium">
          This order was{" "}
          <strong>{order.order_status.toLowerCase()}</strong>. No active
          delivery is in progress.
        </div>
      ) : (
        <div className="my-6 space-y-4">
          {TRACKING_STEPS.map((step, idx) => {
            const isCompleted = idx < activeIndex || order.order_status === ORDER_STATUS.DELIVERED;
            const isCurrent = idx === activeIndex && order.order_status !== ORDER_STATUS.DELIVERED;

            return (
              <div key={step.key} className="flex items-start gap-4">
                <div className="flex flex-col items-center">
                  <div
                    className={`h-8 w-8 rounded-full flex items-center justify-center text-xs font-bold border-2 transition ${
                      isCompleted
                        ? "bg-emerald-500 border-emerald-500 text-white"
                        : isCurrent
                        ? "bg-brand-500 border-brand-500 text-white ring-4 ring-brand-100"
                        : "bg-white border-slate-200 text-slate-400"
                    }`}
                  >
                    {isCompleted ? <Check className="h-4 w-4" /> : idx + 1}
                  </div>
                  {idx < TRACKING_STEPS.length - 1 && (
                    <div
                      className={`w-0.5 h-6 mt-1 ${
                        isCompleted ? "bg-emerald-400" : "bg-slate-200"
                      }`}
                    />
                  )}
                </div>
                <div className="pt-1">
                  <p
                    className={`text-sm font-bold ${
                      isCompleted || isCurrent ? "text-navy-900" : "text-slate-400"
                    }`}
                  >
                    {step.label}
                  </p>
                  <p className="text-xs text-slate-500">{step.description}</p>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <div className="grid sm:grid-cols-2 gap-4 pt-5 border-t border-slate-100">
        <div className="p-4 rounded-xl bg-slate-50 border border-slate-100">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
            Order Summary
          </p>
          <ul className="space-y-1 text-xs text-slate-700">
            {order.items.map((item) => (
              <li key={item.menu_id} className="flex justify-between gap-2">
                <span>
                  {item.quantity}x {item.food_name}
                </span>
                <span className="font-semibold tabular-nums">
                  {formatCurrency(item.subtotal)}
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-2 pt-2 border-t border-slate-200 flex justify-between text-sm font-extrabold text-navy-900">
            <span>Total</span>
            <span className="tabular-nums">{formatCurrency(order.total_amount)}</span>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-slate-50 border border-slate-100 flex flex-col justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
              Delivery Partner &amp; Dispatch
            </p>
            {order.delivery_partner_name || order.delivery_assigned ? (
              <div className="flex items-start gap-3">
                <div className="h-9 w-9 rounded-xl bg-brand-100 text-brand-700 flex items-center justify-center shrink-0">
                  <Truck className="h-4 w-4" />
                </div>
                <div className="space-y-1">
                  <p className="text-sm font-bold text-navy-900">
                    {order.delivery_partner_name || "Assigned Delivery Partner"}
                  </p>
                  {order.delivery_status && (
                    <StatusBadge status={order.delivery_status} />
                  )}
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                A delivery partner will be assigned once the restaurant marks the order ready for pickup.
              </p>
            )}
          </div>

          <p className="mt-3 flex items-center gap-1.5 text-[11px] text-slate-500">
            <Info className="h-3.5 w-3.5 text-brand-500 shrink-0" />
            Order and delivery milestones sync via API polling (live GPS not enabled).
          </p>
        </div>
      </div>
    </div>
  );
}
