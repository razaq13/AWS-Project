import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Clock, ShoppingBag, Store, Truck } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import StatCard from "../../components/StatCard";
import RestaurantCard from "../../components/RestaurantCard";
import OrderCard from "../../components/OrderCard";
import LoadingSpinner from "../../components/LoadingSpinner";
import { ORDER_STATUS, ROLES } from "../../utils/constants";
import restaurantService from "../../services/restaurantService";
import orderService from "../../services/orderService";
import { useAuth } from "../../hooks/useAuth";
import { useCart } from "../../hooks/useCart";
import { formatCurrency } from "../../utils/formatters";

export default function CustomerDashboard() {
  const { user } = useAuth();
  const { totals } = useCart();
  const navigate = useNavigate();

  const [restaurants, setRestaurants] = useState([]);
  const [customerOrders, setCustomerOrders] = useState([]);
  const [loadingData, setLoadingData] = useState(true);

  useEffect(() => {
    let mounted = true;
    Promise.all([
      restaurantService.listRestaurants({ limit: 12 }),
      orderService.getMyOrders({ limit: 10 }),
    ])
      .then(([restRes, ordersRes]) => {
        if (!mounted) return;
        setRestaurants(restRes.data?.restaurants || []);
        setCustomerOrders(ordersRes.data?.orders || []);
      })
      .catch(() => {
        if (!mounted) return;
        setRestaurants([]);
        setCustomerOrders([]);
      })
      .finally(() => {
        if (mounted) setLoadingData(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  const activeOrders = customerOrders.filter(
    (o) =>
      ![
        ORDER_STATUS.DELIVERED,
        ORDER_STATUS.CANCELLED,
        ORDER_STATUS.REJECTED,
      ].includes(o.order_status)
  );
  const completedOrders = customerOrders.filter(
    (o) => o.order_status === ORDER_STATUS.DELIVERED
  );

  const firstName = (user?.name || "Guest").split(" ")[0];

  return (
    <DashboardLayout role={ROLES.CUSTOMER}>
      <div className="space-y-7">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-navy-900">
              Welcome back, {firstName}
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              Delivering to: {user?.address || "Set delivery address at checkout"}
            </p>
          </div>
          <Link
            to="/customer/restaurants"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition shadow-sm"
          >
            Order Food Now <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            title="Active Orders"
            value={activeOrders.length}
            subtitle="Track order milestones"
            icon={Truck}
            accent="orange"
          />
          <StatCard
            title="Completed Orders"
            value={completedOrders.length}
            subtitle="Past delivered meals"
            icon={Clock}
            accent="green"
          />
          <StatCard
            title="Open Kitchens"
            value={restaurants.filter((r) => r.is_open).length}
            subtitle={`Out of ${restaurants.length} listed`}
            icon={Store}
            accent="blue"
          />
          <StatCard
            title="Cart Subtotal"
            value={formatCurrency(totals.subtotal)}
            subtitle={`${totals.itemCount} item(s) in cart`}
            icon={ShoppingBag}
            accent="amber"
          />
        </div>

        {activeOrders.length > 0 && (
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-extrabold text-navy-900">
                Active Orders
              </h2>
              <Link
                to="/customer/orders"
                className="text-xs font-bold text-brand-600 hover:underline"
              >
                All Orders
              </Link>
            </div>
            <div className="space-y-3">
              {activeOrders.slice(0, 3).map((order) => (
                <OrderCard
                  key={order.order_id}
                  order={order}
                  onViewDetails={() =>
                    navigate(`/customer/orders/${order.order_id}`)
                  }
                  actions={
                    <button
                      type="button"
                      onClick={() =>
                        navigate(`/customer/orders/${order.order_id}`)
                      }
                      className="px-3.5 py-1.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold transition"
                    >
                      Track Order
                    </button>
                  }
                />
              ))}
            </div>
          </section>
        )}

        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-extrabold text-navy-900">
              Recommended Restaurants
            </h2>
            <Link
              to="/customer/restaurants"
              className="text-xs font-bold text-brand-600 hover:underline"
            >
              Browse All
            </Link>
          </div>
          {loadingData ? (
            <LoadingSpinner label="Loading restaurants..." />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              {restaurants.slice(0, 3).map((restaurant) => (
                <RestaurantCard
                  key={restaurant.restaurant_id}
                  restaurant={restaurant}
                />
              ))}
            </div>
          )}
        </section>
      </div>
    </DashboardLayout>
  );
}
