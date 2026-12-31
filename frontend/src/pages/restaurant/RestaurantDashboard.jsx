import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  ClipboardList,
  Clock,
  Plus,
  ShoppingBag,
  Store,
  Utensils,
} from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import StatCard from "../../components/StatCard";
import OrderCard from "../../components/OrderCard";
import StatusBadge from "../../components/StatusBadge";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import { ORDER_STATUS, ROLES } from "../../utils/constants";
import restaurantService from "../../services/restaurantService";
import orderService from "../../services/orderService";
import { useToast } from "../../hooks/useToast";

export default function RestaurantDashboard() {
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [dashboard, setDashboard] = useState(null);
  const [busyOrderId, setBusyOrderId] = useState(null);
  const [togglingStatus, setTogglingStatus] = useState(false);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await restaurantService.getOwnerDashboard();
      setDashboard(res.data);
    } catch (err) {
      setError(err.message || "Failed to load restaurant dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleToggleOpen = async () => {
    if (!dashboard?.restaurant) return;
    const nextOpen = !dashboard.restaurant.is_open;
    setTogglingStatus(true);
    try {
      await restaurantService.updateRestaurantStatus(
        dashboard.restaurant.restaurant_id,
        nextOpen
      );
      showToast(
        `Restaurant is now ${nextOpen ? "OPEN" : "CLOSED"} for orders`,
        nextOpen ? "success" : "warning"
      );
      await loadDashboard();
    } catch (err) {
      showToast(err.message || "Failed to update restaurant status", "error");
    } finally {
      setTogglingStatus(false);
    }
  };

  const handleOrderDecision = async (orderId, nextStatus) => {
    setBusyOrderId(orderId);
    try {
      await orderService.updateOrderStatus(orderId, nextStatus);
      showToast(
        `Order ${orderId} ${nextStatus === ORDER_STATUS.ACCEPTED ? "accepted" : "rejected"}`,
        nextStatus === ORDER_STATUS.ACCEPTED ? "success" : "warning"
      );
      await loadDashboard();
    } catch (err) {
      showToast(err.message || "Failed to update order status", "error");
    } finally {
      setBusyOrderId(null);
    }
  };

  const restaurant = dashboard?.restaurant;
  const stats = dashboard?.stats || {};
  const recentOrders = dashboard?.recent_orders || [];
  const pendingOrders = recentOrders.filter((o) =>
    [ORDER_STATUS.PENDING, ORDER_STATUS.PLACED].includes(o.order_status)
  );

  return (
    <DashboardLayout role={ROLES.RESTAURANT}>
      {loading ? (
        <LoadingSpinner label="Loading restaurant overview..." />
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
      ) : !restaurant ? (
        <EmptyState
          icon={Store}
          title="No Restaurant Profile Found"
          description="Create your restaurant profile to start adding menu items and receiving orders."
          actionLabel="Create Restaurant Profile"
          onAction={() => navigate("/restaurant/profile")}
        />
      ) : (
        <div className="space-y-7">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2.5">
                <h1 className="text-2xl sm:text-3xl font-extrabold text-navy-900">
                  {restaurant.restaurant_name}
                </h1>
                <StatusBadge status={restaurant.is_open ? "OPEN" : "CLOSED"} />
              </div>
              <p className="text-sm text-slate-500 mt-1">
                {restaurant.cuisine} • {restaurant.address}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                disabled={togglingStatus}
                onClick={handleToggleOpen}
                className={`px-4 py-2.5 rounded-xl text-xs font-bold border transition disabled:opacity-60 ${
                  restaurant.is_open
                    ? "bg-white border-slate-200 text-navy-800 hover:bg-slate-50"
                    : "bg-emerald-600 border-emerald-600 text-white hover:bg-emerald-700"
                }`}
              >
                {restaurant.is_open ? "Close Restaurant" : "Open Restaurant"}
              </button>
              <Link
                to="/restaurant/menu"
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold transition shadow-sm"
              >
                <Plus className="h-4 w-4" />
                Manage Menu
              </Link>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
            <StatCard
              title="Total Orders"
              value={stats.total_orders ?? 0}
              subtitle="All recorded orders"
              icon={ShoppingBag}
              accent="navy"
            />
            <StatCard
              title="Today's Orders"
              value={stats.todays_orders ?? 0}
              subtitle="UTC day volume"
              icon={ClipboardList}
              accent="blue"
            />
            <StatCard
              title="Menu Items"
              value={stats.total_menu_items ?? 0}
              subtitle="Total dishes"
              icon={Utensils}
              accent="orange"
            />
            <StatCard
              title="Available Food"
              value={stats.available_menu_items ?? 0}
              subtitle="Orderable now"
              icon={CheckCircle2}
              accent="green"
            />
            <StatCard
              title="Pending Orders"
              value={stats.pending_orders ?? 0}
              subtitle="Awaiting decision"
              icon={Clock}
              accent="amber"
            />
            <StatCard
              title="Status"
              value={restaurant.is_open ? "Open" : "Closed"}
              subtitle="Storefront state"
              icon={Store}
              accent={restaurant.is_open ? "green" : "navy"}
            />
          </div>

          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-extrabold text-navy-900">
                Incoming Orders Queue
              </h2>
              <Link
                to="/restaurant/orders"
                className="text-xs font-bold text-brand-600 hover:underline"
              >
                Open Full Order Board
              </Link>
            </div>

            {pendingOrders.length === 0 ? (
              <EmptyState
                title="No pending incoming orders"
                description="New orders placed by customers will appear here for acceptance."
                actionLabel="View All Orders"
                onAction={() => navigate("/restaurant/orders")}
              />
            ) : (
              <div className="space-y-3">
                {pendingOrders.map((order) => (
                  <OrderCard
                    key={order.order_id}
                    order={order}
                    subtitle={`Customer: ${order.customer_name || order.customer_id}`}
                    actions={
                      <>
                        <button
                          type="button"
                          disabled={busyOrderId === order.order_id}
                          onClick={() =>
                            handleOrderDecision(order.order_id, ORDER_STATUS.ACCEPTED)
                          }
                          className="px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold transition disabled:opacity-60"
                        >
                          Accept Order
                        </button>
                        <button
                          type="button"
                          disabled={busyOrderId === order.order_id}
                          onClick={() =>
                            handleOrderDecision(order.order_id, ORDER_STATUS.REJECTED)
                          }
                          className="px-3.5 py-1.5 rounded-xl border border-red-200 text-red-600 hover:bg-red-50 text-xs font-bold transition disabled:opacity-60"
                        >
                          Reject
                        </button>
                      </>
                    }
                  />
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </DashboardLayout>
  );
}
