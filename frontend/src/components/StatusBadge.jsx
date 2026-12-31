import { ORDER_STATUS } from "../utils/constants";

const STATUS_STYLES = {
  [ORDER_STATUS.PENDING]: "bg-amber-50 text-amber-700 border-amber-200",
  [ORDER_STATUS.PLACED]: "bg-amber-50 text-amber-700 border-amber-200",
  [ORDER_STATUS.ACCEPTED]: "bg-sky-50 text-sky-700 border-sky-200",
  [ORDER_STATUS.PREPARING]: "bg-brand-50 text-brand-700 border-brand-200",
  [ORDER_STATUS.READY_FOR_PICKUP]: "bg-indigo-50 text-indigo-700 border-indigo-200",
  [ORDER_STATUS.ASSIGNED]: "bg-cyan-50 text-cyan-700 border-cyan-200",
  [ORDER_STATUS.PICKED_UP]: "bg-violet-50 text-violet-700 border-violet-200",
  [ORDER_STATUS.IN_TRANSIT]: "bg-blue-50 text-blue-700 border-blue-200",
  [ORDER_STATUS.OUT_FOR_DELIVERY]: "bg-blue-50 text-blue-700 border-blue-200",
  [ORDER_STATUS.DELIVERED]: "bg-emerald-50 text-emerald-700 border-emerald-200",
  [ORDER_STATUS.REJECTED]: "bg-red-50 text-red-700 border-red-200",
  [ORDER_STATUS.CANCELLED]: "bg-slate-100 text-slate-600 border-slate-200",
  OPEN: "bg-emerald-50 text-emerald-700 border-emerald-200",
  CLOSED: "bg-red-50 text-red-700 border-red-200",
  AVAILABLE: "bg-emerald-50 text-emerald-700 border-emerald-200",
  UNAVAILABLE: "bg-slate-100 text-slate-600 border-slate-200",
  OUT_OF_STOCK: "bg-amber-50 text-amber-700 border-amber-200",
  ACTIVE: "bg-emerald-50 text-emerald-700 border-emerald-200",
  SUSPENDED: "bg-red-50 text-red-700 border-red-200",
  SUCCESS: "bg-emerald-50 text-emerald-700 border-emerald-200",
  FAILED: "bg-red-50 text-red-700 border-red-200",
};

const LABELS = {
  [ORDER_STATUS.PENDING]: "Pending",
  [ORDER_STATUS.PLACED]: "Order Placed",
  [ORDER_STATUS.ACCEPTED]: "Accepted",
  [ORDER_STATUS.PREPARING]: "Preparing",
  [ORDER_STATUS.READY_FOR_PICKUP]: "Ready for Pickup",
  [ORDER_STATUS.ASSIGNED]: "Assigned",
  [ORDER_STATUS.PICKED_UP]: "Picked Up",
  [ORDER_STATUS.IN_TRANSIT]: "In Transit",
  [ORDER_STATUS.OUT_FOR_DELIVERY]: "Out for Delivery",
  [ORDER_STATUS.DELIVERED]: "Delivered",
  [ORDER_STATUS.REJECTED]: "Rejected",
  [ORDER_STATUS.CANCELLED]: "Cancelled",
  AVAILABLE: "Available",
  OUT_OF_STOCK: "Out of Stock",
};

export default function StatusBadge({ status, className = "" }) {
  const normalized = String(status || "").toUpperCase();
  const style =
    STATUS_STYLES[normalized] || "bg-slate-100 text-slate-700 border-slate-200";
  const label = LABELS[normalized] || normalized.replace(/_/g, " ");

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border whitespace-nowrap ${style} ${className}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {label}
    </span>
  );
}
