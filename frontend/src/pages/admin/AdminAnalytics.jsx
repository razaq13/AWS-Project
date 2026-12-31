import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  BarChart3,
  Bike,
  Calendar,
  Clock,
  Download,
  IndianRupee,
  RefreshCw,
  ShoppingBag,
  Store,
  TrendingUp,
  Users,
} from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import StatCard from "../../components/StatCard";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import StatusBadge from "../../components/StatusBadge";
import { ROLES } from "../../utils/constants";
import { useToast } from "../../hooks/useToast";
import adminService from "../../services/adminService";
import { formatCurrency } from "../../utils/formatters";

const RANGE_PRESETS = [
  { id: "today", label: "Today" },
  { id: "7d", label: "Last 7 Days" },
  { id: "30d", label: "Last 30 Days" },
  { id: "90d", label: "Last 90 Days" },
  { id: "custom", label: "Custom Range" },
];

const EXPORT_TYPES = [
  { id: "summary", label: "Summary CSV" },
  { id: "orders", label: "Orders CSV" },
  { id: "restaurants", label: "Restaurants CSV" },
  { id: "delivery", label: "Delivery CSV" },
  { id: "customers", label: "Customers CSV" },
];

export default function AdminAnalytics() {
  const { showToast } = useToast();

  const [rangeKey, setRangeKey] = useState("30d");
  const [groupBy, setGroupBy] = useState("day");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [appliedCustom, setAppliedCustom] = useState({ start: "", end: "" });

  const [overview, setOverview] = useState(null);
  const [orderData, setOrderData] = useState(null);
  const [revenueData, setRevenueData] = useState(null);
  const [restaurantData, setRestaurantData] = useState(null);
  const [deliveryData, setDeliveryData] = useState(null);
  const [customerData, setCustomerData] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [exporting, setExporting] = useState(null);

  const buildQueryParams = useCallback(() => {
    const params = { range: rangeKey, group_by: groupBy };
    if (rangeKey === "custom") {
      params.start_date = appliedCustom.start;
      params.end_date = appliedCustom.end;
    }
    return params;
  }, [rangeKey, groupBy, appliedCustom]);

  const loadAnalytics = useCallback(async () => {
    if (rangeKey === "custom" && (!appliedCustom.start || !appliedCustom.end)) {
      return;
    }
    setLoading(true);
    setError("");
    const params = buildQueryParams();
    try {
      const [ovRes, ordRes, revRes, restRes, delRes, custRes] = await Promise.all([
        adminService.getAnalyticsOverview(params),
        adminService.getOrderAnalytics(params),
        adminService.getRevenueAnalytics(params),
        adminService.getRestaurantAnalytics({ ...params, limit: 15, page: 1 }),
        adminService.getDeliveryAnalytics(params),
        adminService.getCustomerAnalytics(params),
      ]);
      setOverview(ovRes.data || null);
      setOrderData(ordRes.data || null);
      setRevenueData(revRes.data || null);
      setRestaurantData(restRes.data || null);
      setDeliveryData(delRes.data || null);
      setCustomerData(custRes.data || null);
    } catch (err) {
      setError(err?.message || "Failed to load platform analytics");
    } finally {
      setLoading(false);
    }
  }, [rangeKey, appliedCustom, buildQueryParams]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  const handleApplyCustomRange = (e) => {
    e.preventDefault();
    if (!startDate || !endDate) {
      showToast("Select both start and end dates.", "error");
      return;
    }
    if (startDate > endDate) {
      showToast("Start date cannot be after end date.", "error");
      return;
    }
    setAppliedCustom({ start: startDate, end: endDate });
  };

  const handleExport = async (type) => {
    if (exporting) return;
    if (rangeKey === "custom" && (!appliedCustom.start || !appliedCustom.end)) {
      showToast("Apply a valid custom date range before exporting.", "error");
      return;
    }
    setExporting(type);
    try {
      const params = { ...buildQueryParams(), type };
      const res = await adminService.exportReportCsv(params);
      const blobUrl = URL.createObjectURL(res.data);
      const link = document.createElement("a");
      const disposition = res.headers?.["content-disposition"] || "";
      const match = disposition.match(/filename="?([^"]+)"?/i);
      link.href = blobUrl;
      link.download = match ? match[1] : `cravecloud-${type}.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(blobUrl);
      showToast(`Exported ${type} CSV report`, "success");
    } catch (err) {
      showToast(err?.message || "Failed to export CSV report", "error");
    } finally {
      setExporting(null);
    }
  };

  const orderTrends = orderData?.trends || [];
  const maxOrderCount = Math.max(1, ...orderTrends.map((t) => t.total_orders || 0));
  const valueTrends = revenueData?.trends || [];
  const maxOrderValue = Math.max(1, ...valueTrends.map((t) => t.order_value || 0));

  return (
    <DashboardLayout role={ROLES.ADMIN}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">
              Analytics, Reports &amp; Business Intelligence
            </h1>
            <p className="text-sm text-slate-500">
              Real-time metrics queried from DynamoDB GSIs (UTC boundaries).
            </p>
          </div>
          <button
            type="button"
            onClick={loadAnalytics}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-navy-800"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh Data
          </button>
        </div>

        {/* Date Filter & Grouping Controls */}
        <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-card space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <Calendar className="h-4 w-4 text-brand-500 shrink-0" />
              {RANGE_PRESETS.map((preset) => (
                <button
                  key={preset.id}
                  type="button"
                  onClick={() => setRangeKey(preset.id)}
                  className={`px-3.5 py-1.5 rounded-full text-xs font-bold border transition ${
                    rangeKey === preset.id
                      ? "bg-navy-900 text-white border-navy-900"
                      : "bg-white text-slate-600 border-slate-200 hover:border-slate-300"
                  }`}
                >
                  {preset.label}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2 text-xs">
              <span className="font-bold text-slate-500">Group Trends:</span>
              {["day", "week", "month"].map((gb) => (
                <button
                  key={gb}
                  type="button"
                  onClick={() => setGroupBy(gb)}
                  className={`px-3 py-1.5 rounded-lg font-bold capitalize border transition ${
                    groupBy === gb
                      ? "bg-brand-500 text-white border-brand-500"
                      : "bg-slate-50 text-slate-600 border-slate-200"
                  }`}
                >
                  {gb}
                </button>
              ))}
            </div>
          </div>

          {rangeKey === "custom" && (
            <form
              onSubmit={handleApplyCustomRange}
              className="flex flex-wrap items-end gap-3 pt-2 border-t border-slate-100"
            >
              <div>
                <label className="block text-[11px] font-bold text-slate-500 mb-1">
                  Start Date (UTC)
                </label>
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-500 mb-1">
                  End Date (UTC)
                </label>
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs"
                />
              </div>
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold"
              >
                Apply Date Range
              </button>
            </form>
          )}

          {/* Export Buttons */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
            <span className="text-[11px] text-slate-500">
              {overview?.date_range
                ? `Active Window: ${overview.date_range.start_date} to ${overview.date_range.end_date} (UTC)`
                : "Select a window"}
            </span>
            <div className="flex flex-wrap items-center gap-2">
              {EXPORT_TYPES.map((exp) => (
                <button
                  key={exp.id}
                  type="button"
                  disabled={Boolean(exporting)}
                  onClick={() => handleExport(exp.id)}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-slate-200 hover:border-brand-300 bg-slate-50 hover:bg-white text-xs font-bold text-navy-800 transition disabled:opacity-60"
                >
                  <Download className="h-3.5 w-3.5 text-brand-500" />
                  {exporting === exp.id ? "Exporting..." : exp.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {loading ? (
          <LoadingSpinner label="Aggregating platform analytics..." />
        ) : error ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">{error}</p>
            <button
              type="button"
              onClick={loadAnalytics}
              className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
            >
              Retry
            </button>
          </div>
        ) : !overview ? (
          <EmptyState
            icon={BarChart3}
            title="Apply custom date filter"
            description="Select start and end dates to calculate analytics."
          />
        ) : (
          <div className="space-y-6">
            {/* Overview KPI Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
              <StatCard
                title="Total Orders"
                value={overview.total_orders}
                subtitle={`${overview.cancelled_orders} cancelled/rejected`}
                icon={ShoppingBag}
                accent="blue"
              />
              <StatCard
                title="Completed Orders"
                value={overview.completed_orders}
                subtitle={
                  overview.completion_rate !== null
                    ? `${overview.completion_rate}% completion rate`
                    : "Rate unavailable"
                }
                icon={TrendingUp}
                accent="green"
              />
              <StatCard
                title="Gross Order Value"
                value={formatCurrency(overview.total_order_value)}
                subtitle="Excludes cancelled/rejected"
                icon={IndianRupee}
                accent="orange"
              />
              <StatCard
                title="Avg Order Value"
                value={
                  overview.average_order_value !== null
                    ? formatCurrency(overview.average_order_value)
                    : "Unavailable"
                }
                subtitle={`${overview.qualifying_orders} qualifying order(s)`}
                icon={BarChart3}
                accent="amber"
              />
              <StatCard
                title="Active Restaurants"
                value={overview.active_restaurants}
                subtitle={`Of ${overview.total_restaurants} total`}
                icon={Store}
                accent="orange"
              />
              <StatCard
                title="Active Partners"
                value={overview.active_delivery_partners}
                subtitle="ACTIVE fleet accounts"
                icon={Bike}
                accent="blue"
              />
            </div>

            {overview.metric_disclaimer && (
              <div className="px-4 py-2.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
                <strong>Metric Note:</strong> {overview.metric_disclaimer} Reports are operational summaries and not audited financial statements.
              </div>
            )}

            {/* Order Trends & Order Value Charts */}
            <div className="grid lg:grid-cols-2 gap-6">
              <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-extrabold text-navy-900">
                    Order Trends ({groupBy})
                  </h2>
                  <div className="flex items-center gap-3 text-[11px] font-semibold">
                    <span className="flex items-center gap-1">
                      <span className="h-2.5 w-2.5 rounded-sm bg-emerald-500" />
                      Completed
                    </span>
                    <span className="flex items-center gap-1">
                      <span className="h-2.5 w-2.5 rounded-sm bg-brand-500" />
                      Pending
                    </span>
                    <span className="flex items-center gap-1">
                      <span className="h-2.5 w-2.5 rounded-sm bg-slate-300" />
                      Cancelled
                    </span>
                  </div>
                </div>

                {orderTrends.length === 0 ? (
                  <p className="text-xs text-slate-500 py-8 text-center">
                    No order activity recorded in this window.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {orderTrends.map((row) => {
                      const pct = (row.total_orders / maxOrderCount) * 100;
                      const compPct = row.total_orders
                        ? (row.completed_orders / row.total_orders) * pct
                        : 0;
                      const pendPct = row.total_orders
                        ? (row.pending_orders / row.total_orders) * pct
                        : 0;
                      const cancPct = Math.max(0, pct - compPct - pendPct);
                      return (
                        <div key={row.period} className="space-y-1 text-xs">
                          <div className="flex justify-between font-semibold text-slate-700">
                            <span>{row.period}</span>
                            <span className="tabular-nums">
                              {row.total_orders} order{row.total_orders === 1 ? "" : "s"}
                            </span>
                          </div>
                          <div className="h-3 rounded-full bg-slate-100 overflow-hidden flex">
                            <div
                              style={{ width: `${compPct}%` }}
                              className="bg-emerald-500"
                              title={`Completed: ${row.completed_orders}`}
                            />
                            <div
                              style={{ width: `${pendPct}%` }}
                              className="bg-brand-500"
                              title={`Pending: ${row.pending_orders}`}
                            />
                            <div
                              style={{ width: `${cancPct}%` }}
                              className="bg-slate-300"
                              title={`Cancelled: ${row.cancelled_orders}`}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-extrabold text-navy-900">
                    Gross Order Value Trends ({groupBy})
                  </h2>
                  <span className="text-xs font-bold text-brand-600">
                    Delivered: {formatCurrency(revenueData?.summary?.delivered_order_value || 0)}
                  </span>
                </div>

                {valueTrends.length === 0 ? (
                  <p className="text-xs text-slate-500 py-8 text-center">
                    No qualifying order value in this window.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {valueTrends.map((row) => {
                      const pct = Math.max(4, (row.order_value / maxOrderValue) * 100);
                      return (
                        <div key={row.period} className="space-y-1 text-xs">
                          <div className="flex justify-between font-semibold text-slate-700">
                            <span>{row.period}</span>
                            <span className="tabular-nums">
                              {formatCurrency(row.order_value)} (AOV:{" "}
                              {row.average_order_value !== null
                                ? formatCurrency(row.average_order_value)
                                : "—"}
                              )
                            </span>
                          </div>
                          <div className="h-3 rounded-full bg-slate-100 overflow-hidden">
                            <div
                              style={{ width: `${pct}%` }}
                              className="h-full bg-brand-500 rounded-full"
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>

            {/* Order Status Breakdown & Delivery Analytics */}
            <div className="grid lg:grid-cols-2 gap-6">
              <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card space-y-4">
                <h2 className="text-base font-extrabold text-navy-900">
                  Order Status Distribution
                </h2>
                {!(orderData?.status_distribution || []).length ? (
                  <p className="text-xs text-slate-500">No orders in window.</p>
                ) : (
                  <div className="flex flex-wrap gap-2.5">
                    {orderData.status_distribution.map((entry) => (
                      <div
                        key={entry.status}
                        className="px-3.5 py-2 rounded-xl bg-slate-50 border border-slate-100 flex items-center gap-2 text-xs"
                      >
                        <StatusBadge status={entry.status} />
                        <span className="font-extrabold text-navy-900 tabular-nums">
                          {entry.count}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card space-y-4">
                <h2 className="text-base font-extrabold text-navy-900 flex items-center gap-2">
                  <Clock className="h-4 w-4 text-brand-500" />
                  Delivery Performance
                </h2>
                <div className="grid grid-cols-3 gap-3 text-xs">
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                    <p className="text-slate-400">Completed</p>
                    <p className="text-lg font-extrabold text-navy-900 tabular-nums">
                      {deliveryData?.total_completed_deliveries ?? 0}
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                    <p className="text-slate-400">Active</p>
                    <p className="text-lg font-extrabold text-navy-900 tabular-nums">
                      {deliveryData?.active_deliveries ?? 0}
                    </p>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                    <p className="text-slate-400">Avg Duration</p>
                    <p className="text-lg font-extrabold text-navy-900 tabular-nums">
                      {deliveryData?.average_delivery_duration_minutes !== null &&
                      deliveryData?.average_delivery_duration_minutes !== undefined
                        ? `${deliveryData.average_delivery_duration_minutes}m`
                        : "Unavailable"}
                    </p>
                  </div>
                </div>
                <p className="text-[11px] text-slate-400">
                  Average duration computed from {deliveryData?.duration_sample_size ?? 0} deliveries with recorded pickup &amp; drop-off timestamps.
                </p>
              </div>
            </div>

            {/* Restaurant Performance Table */}
            <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card space-y-4">
              <h2 className="text-base font-extrabold text-navy-900">
                Restaurant Performance Summary
              </h2>
              {!(restaurantData?.restaurants || []).length ? (
                <p className="text-xs text-slate-500">No restaurants found.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="border-b border-slate-100 uppercase tracking-wider text-slate-400">
                        <th className="py-3 px-3">Restaurant</th>
                        <th className="py-3 px-3">Cuisine</th>
                        <th className="py-3 px-3">Orders</th>
                        <th className="py-3 px-3">Completed</th>
                        <th className="py-3 px-3">Order Value</th>
                        <th className="py-3 px-3">Completion Rate</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {restaurantData.restaurants.map((r) => (
                        <tr key={r.restaurant_id}>
                          <td className="py-3 px-3 font-bold text-navy-900">
                            {r.restaurant_name}
                          </td>
                          <td className="py-3 px-3 text-slate-600">{r.cuisine}</td>
                          <td className="py-3 px-3 font-bold tabular-nums">
                            {r.total_orders}
                          </td>
                          <td className="py-3 px-3 tabular-nums">
                            {r.completed_orders}
                          </td>
                          <td className="py-3 px-3 font-bold tabular-nums">
                            {formatCurrency(r.order_value)}
                          </td>
                          <td className="py-3 px-3 tabular-nums">
                            {r.completion_rate !== null
                              ? `${r.completion_rate}%`
                              : "N/A"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Customer Activity Summary */}
            <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card space-y-4">
              <h2 className="text-base font-extrabold text-navy-900 flex items-center gap-2">
                <Users className="h-4 w-4 text-brand-500" />
                Customer Growth &amp; Repeat Activity (Anonymized)
              </h2>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                  <p className="text-slate-400">Total Registered</p>
                  <p className="text-lg font-extrabold text-navy-900 tabular-nums">
                    {customerData?.total_registered_customers ?? 0}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                  <p className="text-slate-400">New in Window</p>
                  <p className="text-lg font-extrabold text-navy-900 tabular-nums">
                    {customerData?.new_registrations_in_range ?? 0}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                  <p className="text-slate-400">Repeat Customers</p>
                  <p className="text-lg font-extrabold text-navy-900 tabular-nums">
                    {customerData?.repeat_customers ?? 0}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                  <p className="text-slate-400">Avg Orders / Buyer</p>
                  <p className="text-lg font-extrabold text-navy-900 tabular-nums">
                    {customerData?.average_orders_per_customer !== null &&
                    customerData?.average_orders_per_customer !== undefined
                      ? customerData.average_orders_per_customer
                      : "Unavailable"}
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
