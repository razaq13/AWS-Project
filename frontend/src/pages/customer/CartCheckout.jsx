import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Minus,
  Plus,
  ShoppingBag,
  Store,
  Trash2,
} from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import ConfirmationModal from "../../components/ConfirmationModal";
import { ROLES } from "../../utils/constants";
import { useCart } from "../../hooks/useCart";
import { useToast } from "../../hooks/useToast";
import { formatCurrency, handleImageError } from "../../utils/formatters";

export default function CartCheckout() {
  const {
    cart,
    totals,
    loading,
    updatingItemId,
    updateQuantity,
    removeItem,
    clearCart,
  } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [confirmClearOpen, setConfirmClearOpen] = useState(false);

  const handleQuantityChange = async (menuId, delta) => {
    const res = await updateQuantity(menuId, delta);
    if (res?.error) {
      showToast(res.error, "error");
    }
  };

  const handleRemoveItem = async (item) => {
    const res = await removeItem(item.menu_id);
    if (res?.error) {
      showToast(res.error, "error");
    } else {
      showToast(`Removed ${item.food_name} from cart`, "info");
    }
  };

  const handleClearCart = async () => {
    const res = await clearCart();
    setConfirmClearOpen(false);
    if (res?.error) {
      showToast(res.error, "error");
    } else {
      showToast("Cart cleared", "info");
    }
  };

  const continueShoppingPath = cart.restaurant_id
    ? `/customer/restaurants/${cart.restaurant_id}`
    : "/customer/restaurants";

  return (
    <DashboardLayout role={ROLES.CUSTOMER}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">
              Shopping Cart
            </h1>
            <p className="text-sm text-slate-500">
              Review your dishes, adjust quantities, and proceed to secure backend checkout.
            </p>
          </div>
          {cart.items.length > 0 && (
            <button
              type="button"
              onClick={() => setConfirmClearOpen(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-red-200 text-red-600 hover:bg-red-50 text-xs font-bold transition"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear Cart
            </button>
          )}
        </div>

        {loading && cart.items.length === 0 ? (
          <LoadingSpinner label="Syncing your cart from DynamoDB..." />
        ) : cart.items.length === 0 ? (
          <EmptyState
            icon={ShoppingBag}
            title="Your cart is empty"
            description="Browse partner kitchens and add dishes to build your order."
            action={
              <Link
                to="/customer/restaurants"
                className="px-5 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition"
              >
                Explore Restaurants
              </Link>
            }
          />
        ) : (
          <div className="grid lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-7 space-y-4">
              <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card">
                <div className="flex items-center justify-between gap-3 pb-4 border-b border-slate-100">
                  <div className="flex items-center gap-2.5">
                    <div className="h-9 w-9 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center">
                      <Store className="h-4 w-4" />
                    </div>
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                        Ordering From
                      </p>
                      <h2 className="text-base font-extrabold text-navy-900">
                        {cart.restaurant_name || "Selected Restaurant"}
                      </h2>
                    </div>
                  </div>
                  <Link
                    to={continueShoppingPath}
                    className="text-xs font-bold text-brand-600 hover:underline"
                  >
                    + Add More Items
                  </Link>
                </div>

                <div className="divide-y divide-slate-100 mt-1">
                  {cart.items.map((item) => {
                    const isBusy = updatingItemId === item.menu_id;
                    const unitPrice = Number(item.unit_price ?? item.price ?? 0);
                    return (
                      <div
                        key={item.menu_id}
                        className="py-4 flex items-center justify-between gap-4"
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <img
                            src={item.image_url}
                            alt={item.food_name}
                            onError={(e) => handleImageError(e, item.food_name)}
                            className="h-16 w-16 rounded-xl object-cover shrink-0 bg-brand-50"
                          />
                          <div className="min-w-0">
                            <p className="text-sm font-bold text-navy-900 truncate">
                              {item.food_name}
                            </p>
                            <p className="text-xs text-slate-500 mt-0.5">
                              {formatCurrency(unitPrice)} each
                              {!item.availability && (
                                <span className="ml-2 text-red-600 font-semibold">
                                  (Unavailable)
                                </span>
                              )}
                            </p>
                          </div>
                        </div>

                        <div className="flex items-center gap-3 shrink-0">
                          <div className="inline-flex items-center border border-slate-200 rounded-xl bg-slate-50">
                            <button
                              type="button"
                              disabled={isBusy}
                              aria-label={`Decrease quantity of ${item.food_name}`}
                              onClick={() => handleQuantityChange(item.menu_id, -1)}
                              className="p-2 text-slate-600 hover:text-navy-900 disabled:opacity-40"
                            >
                              <Minus className="h-3.5 w-3.5" />
                            </button>
                            <span className="px-2.5 text-xs font-bold text-navy-900 tabular-nums">
                              {item.quantity}
                            </span>
                            <button
                              type="button"
                              disabled={isBusy}
                              aria-label={`Increase quantity of ${item.food_name}`}
                              onClick={() => handleQuantityChange(item.menu_id, 1)}
                              className="p-2 text-slate-600 hover:text-navy-900 disabled:opacity-40"
                            >
                              <Plus className="h-3.5 w-3.5" />
                            </button>
                          </div>

                          <p className="w-20 text-right text-sm font-bold text-navy-900 tabular-nums">
                            {formatCurrency(unitPrice * item.quantity)}
                          </p>

                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => handleRemoveItem(item)}
                            className="p-2 text-slate-400 hover:text-red-500 disabled:opacity-40"
                            aria-label={`Remove ${item.food_name}`}
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div>
                <Link
                  to={continueShoppingPath}
                  className="inline-flex items-center gap-2 text-sm font-bold text-navy-800 hover:text-brand-600 transition"
                >
                  Continue Shopping
                </Link>
              </div>
            </div>

            <div className="lg:col-span-5">
              <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-card space-y-5">
                <h2 className="text-lg font-extrabold text-navy-900">
                  Order Summary
                </h2>

                <div className="space-y-2.5 pt-2 border-t border-slate-100 text-sm">
                  <div className="flex justify-between text-slate-600">
                    <span>Items ({totals.itemCount})</span>
                    <span className="font-semibold tabular-nums">
                      {formatCurrency(totals.subtotal)}
                    </span>
                  </div>
                  <div className="flex justify-between text-slate-600">
                    <span>Estimated Delivery Fee</span>
                    <span className="font-semibold tabular-nums">
                      {formatCurrency(totals.deliveryFee)}
                    </span>
                  </div>
                  <div className="flex justify-between text-base font-extrabold text-navy-900 pt-3 border-t border-slate-100">
                    <span>Estimated Total</span>
                    <span className="tabular-nums">
                      {formatCurrency(totals.total)}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400">
                    Final taxes, fees, and menu prices are verified by the Flask server at checkout.
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => navigate("/customer/checkout")}
                  className="w-full py-3.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white font-bold text-sm transition shadow-sm flex items-center justify-center gap-2"
                >
                  Proceed to Checkout
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      <ConfirmationModal
        isOpen={confirmClearOpen}
        title="Clear shopping cart?"
        message="This will remove all items currently saved in your cart."
        confirmText="Clear Cart"
        variant="danger"
        onCancel={() => setConfirmClearOpen(false)}
        onConfirm={handleClearCart}
      />
    </DashboardLayout>
  );
}
