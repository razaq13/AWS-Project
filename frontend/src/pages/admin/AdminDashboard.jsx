import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  Bike,
  ClipboardList,
  RefreshCw,
  Settings,
  Shield,
  Store,
  Users,
} from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import StatCard from "../../components/StatCard";
import StatusBadge from "../../components/StatusBadge";
import LoadingSpinner from "../../components/LoadingSpinner";
import { ROLES } from "../../utils/constants";
import adminService from "../../services/adminService";
import { formatCurrency, formatDateTime } from "../../utils/formatters";

export default function AdminDashboard() {
  const [dashboard, setDashboard] = useState(null);
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [dashRes, setRes] = await Promise.all([
        adminService.getDashboard(),
        adminService.getSettings(),
      ]);
      setDashboard(dashRes.data || null);
      setSettings(setRes.data?.settings || null);
    } catch (err) {
      setError(err?.message || "Failed to load admin overview");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const stats = dashboard?.stats || {};
  const recentOrders = dashboard?.recent_orders || [];
  const recentAudits = dashboard?.recent_audits || [];

  return (
    <DashboardLayout role={ROLES.ADMIN}>
      {loading ? (
        <LoadingSpinner label="Loading platform governance overview..." />
      ) : error ? (
        <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
          <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
          <p className="text-sm font-semibold text-red-800">{error}</p>
          <button
            type="button"
            onClick={loadData}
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
                Platform Operations Overview
              </h1>
              <p className="text-sm text-slate-500 mt-1">
                Real-time visibility across accounts, restaurants, couriers, orders, and audit history.
              </p>
            </div>
            <div className="flex items-center gap-2.5">
              <Link
                to="/admin/analytics"
                className="px-4 py-2 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold transition shadow-sm"
              >
                Analytics &amp; BI Reports
              </Link>
              <button
                type="button"
                onClick={loadData}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-navy-800 transition"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
            <StatCard
              title="Total Customers"
              value={stats.total_customers ?? 0}
              subtitle="Registered buyers"
              icon={Users}
              accent="blue"
            />
            <StatCard
              title="Total Restaurants"
              value={stats.total_restaurants ?? 0}
              subtitle="Partner kitchens"
              icon={Store}
              accent="orange"
            />
            <StatCard
              title="Delivery Partners"
              value={stats.total_delivery_partners ?? 0}
              subtitle="Registered fleet"
              icon={Bike}
              accent="amber"
            />
            <StatCard
              title="Total Orders"
              value={stats.total_orders ?? 0}
              subtitle={`${stats.pending_orders ?? 0} pending • ${stats.completed_orders ?? 0} delivered`}
              icon={ClipboardList}
              accent="green"
            />
            <StatCard
              title="Active Deliveries"
              value={stats.active_deliveries ?? 0}
              subtitle={`${stats.cancelled_orders ?? 0} cancelled/rejected`}
              icon={Shield}
              accent="orange"
            />
          </div>

          <div className="grid lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-7 bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-extrabold text-navy-900">
                  Recent Platform Orders
                </h2>
                <Link
                  to="/admin/orders"
                  className="text-xs font-bold text-brand-600 hover:underline"
                >
                  View All Orders
                </Link>
              </div>
              {recentOrders.length === 0 ? (
                <p className="text-xs text-slate-500 py-4">No platform orders recorded yet.</p>
              ) : (
                <div className="divide-y divide-slate-100">
                  {recentOrders.map((order) => (
                    <div
                      key={order.order_id}
                      className="py-3 flex flex-wrap items-center justify-between gap-3 text-xs"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-extrabold text-navy-900">
                            {order.order_id}
                          </span>
                          <StatusBadge status={order.order_status} />
                        </div>
                        <p className="text-slate-500 mt-0.5">
                          {order.customer_name} • {order.restaurant_name}
                        </p>
                      </div>
                      <span className="font-extrabold text-navy-900 tabular-nums">
                        {formatCurrency(order.total_amount)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="lg:col-span-5 space-y-5">
              <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-extrabold text-navy-900">
                    Recent Admin Audit Activity
                  </h2>
                  <Link
                    to="/admin/audit-logs"
                    className="text-xs font-bold text-brand-600 hover:underline"
                  >
                    Full Log
                  </Link>
                </div>
                {recentAudits.length === 0 ? (
                  <p className="text-xs text-slate-500 py-2">
                    No administrative actions recorded yet.
                  </p>
                ) : (
                  <ul className="divide-y divide-slate-100 text-xs">
                    {recentAudits.map((log) => (
                      <li key={log.audit_id} className="py-2.5 space-y-0.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold text-navy-900">
                            {log.action.replace(/_/g, " ")}
                          </span>
                          <StatusBadge status={log.result} />
                        </div>
                        <p className="text-slate-500">
                          {log.target_type}:{log.target_id} ({log.previous_value} → {log.new_value})
                        </p>
                        <p className="text-[11px] text-slate-400">
                          {formatDateTime(log.created_at)}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              {settings && (
                <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card space-y-3">
                  <h2 className="text-sm font-extrabold text-navy-900 flex items-center gap-2">
                    <Settings className="h-4 w-4 text-brand-500" />
                    Platform Runtime Settings
                  </h2>
                  <dl className="grid grid-cols-2 gap-2.5 text-xs">
                    <div className="p-2.5 rounded-xl bg-slate-50">
                      <dt className="text-slate-400">Environment</dt>
                      <dd className="font-bold text-navy-900">{settings.environment}</dd>
                    </div>
                    <div className="p-2.5 rounded-xl bg-slate-50">
                      <dt className="text-slate-400">AWS Region</dt>
                      <dd className="font-bold text-navy-900">{settings.aws_region}</dd>
                    </div>
                    <div className="p-2.5 rounded-xl bg-slate-50">
                      <dt className="text-slate-400">Delivery Fee</dt>
                      <dd className="font-bold text-navy-900">
                        {formatCurrency(settings.default_delivery_fee)}
                      </dd>
                    </div>
                    <div className="p-2.5 rounded-xl bg-slate-50">
                      <dt className="text-slate-400">AWS SNS</dt>
                      <dd className="font-bold text-navy-900">
                        {settings.sns_enabled ? "Enabled" : "Disabled (Local)"}
                      </dd>
                    </div>
                  </dl>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
