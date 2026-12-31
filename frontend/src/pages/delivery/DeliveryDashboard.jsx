import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  Bike,
  CheckCircle2,
  Clock,
  Package,
  RefreshCw,
} from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import StatCard from "../../components/StatCard";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import StatusBadge from "../../components/StatusBadge";
import { DELIVERY_STATUS, ROLES } from "../../utils/constants";
import deliveryService from "../../services/deliveryService";
import { formatCurrency, formatDateTime } from "../../utils/formatters";

export default function DeliveryDashboard() {
  const navigate = useNavigate();
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await deliveryService.getDashboard();
      setDashboard(res.data || null);
    } catch (err) {
      setError(err?.message || "Failed to load delivery dashboard");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const profile = dashboard?.profile || {};
  const stats = dashboard?.stats || {};
  const recentActivity = dashboard?.recent_activity || [];

  return (
    <DashboardLayout role={ROLES.DELIVERY_PARTNER}>
      {loading ? (
        <LoadingSpinner label="Loading delivery partner overview..." />
      ) : error ? (
        <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
          <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
          <p className="text-sm font-semibold text-red-800">{error}</p>
          <button
            type="button"
            onClick={loadDashboard}
            className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
          >
            Retry
          </button>
        </div>
      ) : (
        <div className="space-y-7">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-navy-900">
                Welcome back, {(profile.name || "Partner").split(" ")[0]}
              </h1>
              <p className="text-sm text-slate-500 mt-1">
                {profile.vehicle || "Delivery Fleet"} •{" "}
                {profile.address || "Active Zone"}
              </p>
            </div>
            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={loadDashboard}
                className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-navy-800 transition"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh
              </button>
              <Link
                to="/delivery/assignments"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition shadow-sm"
              >
                View Assignments <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              title="Available Pickups"
              value={stats.available_count ?? 0}
              subtitle="Ready for pickup"
              icon={Clock}
              accent="amber"
            />
            <StatCard
              title="Active Deliveries"
              value={stats.active_count ?? 0}
              subtitle="Assigned or in transit"
              icon={Bike}
              accent="orange"
            />
            <StatCard
              title="Completed Deliveries"
              value={stats.completed_count ?? 0}
              subtitle="Successfully delivered"
              icon={CheckCircle2}
              accent="green"
            />
            <StatCard
              title="Total Assignments"
              value={stats.total_deliveries ?? 0}
              subtitle="All recorded trips"
              icon={Package}
              accent="blue"
            />
          </div>

          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-extrabold text-navy-900">
                Recent Delivery Activity
              </h2>
              <Link
                to="/delivery/assignments"
                className="text-xs font-bold text-brand-600 hover:underline"
              >
                Manage All
              </Link>
            </div>

            {recentActivity.length === 0 ? (
              <EmptyState
                icon={Bike}
                title="No deliveries claimed yet"
                description="Visit Available Assignments to accept orders marked Ready for Pickup."
                action={
                  <Link
                    to="/delivery/assignments"
                    className="px-5 py-2.5 rounded-xl bg-brand-500 text-white text-sm font-bold"
                  >
                    Browse Available Pickups
                  </Link>
                }
              />
            ) : (
              <div className="space-y-3">
                {recentActivity.map((item) => (
                  <div
                    key={item.delivery_id || item.order_id}
                    className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card flex flex-wrap items-center justify-between gap-4"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-extrabold text-navy-900">
                          {item.order_id}
                        </span>
                        <StatusBadge status={item.delivery_status} />
                      </div>
                      <p className="text-xs text-slate-600">
                        <span className="font-semibold text-navy-800">
                          {item.restaurant_name}
                        </span>{" "}
                        → {item.customer_name} • {item.items_summary}
                      </p>
                      <p className="text-[11px] text-slate-400">
                        {item.delivery_status === DELIVERY_STATUS.DELIVERED
                          ? `Delivered ${formatDateTime(item.delivered_at)}`
                          : `Assigned ${formatDateTime(item.assigned_at)}`}
                      </p>
                    </div>

                    <div className="flex items-center gap-3">
                      <span className="text-sm font-extrabold text-navy-900 tabular-nums">
                        {formatCurrency(item.total_amount)}
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          navigate(`/delivery/orders/${item.order_id}`)
                        }
                        className="px-3.5 py-2 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold transition"
                      >
                        View Details
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </DashboardLayout>
  );
}
