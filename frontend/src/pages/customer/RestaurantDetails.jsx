import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  Clock,
  MapPin,
  Phone,
  ShoppingBag,
  Star,
  X,
} from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import SearchBar from "../../components/SearchBar";
import CategoryFilter from "../../components/CategoryFilter";
import FoodCard from "../../components/FoodCard";
import StatusBadge from "../../components/StatusBadge";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import ConfirmationModal from "../../components/ConfirmationModal";
import { ROLES } from "../../utils/constants";
import restaurantService from "../../services/restaurantService";
import { useCart } from "../../hooks/useCart";
import { useToast } from "../../hooks/useToast";
import {
  formatCurrency,
  getFallbackImage,
  handleImageError,
} from "../../utils/formatters";

export default function RestaurantDetails() {
  const { restaurantId } = useParams();
  const navigate = useNavigate();
  const { cart, totals, addItem, replaceCartAndAdd, updateQuantity } = useCart();
  const { showToast } = useToast();

  const [restaurant, setRestaurant] = useState(null);
  const [menuItems, setMenuItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("All");
  const [cartConflict, setCartConflict] = useState(null);
  const [selectedFood, setSelectedFood] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [restRes, menuRes] = await Promise.all([
        restaurantService.getRestaurant(restaurantId),
        restaurantService.getMenu(restaurantId, { available_only: "true" }),
      ]);
      setRestaurant(restRes.data?.restaurant || null);
      setMenuItems(menuRes.data?.menu || []);
    } catch (err) {
      if (err.status === 404) {
        setRestaurant(null);
      } else {
        setError(err.message || "Failed to load restaurant details.");
      }
    } finally {
      setLoading(false);
    }
  }, [restaurantId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const categories = useMemo(() => {
    const unique = Array.from(new Set(menuItems.map((m) => m.category)));
    return ["All", ...unique];
  }, [menuItems]);

  const filteredMenu = useMemo(() => {
    const q = search.trim().toLowerCase();
    return menuItems.filter((item) => {
      const matchCat =
        selectedCategory === "All" || item.category === selectedCategory;
      const matchSearch =
        !q ||
        item.food_name.toLowerCase().includes(q) ||
        (item.description || "").toLowerCase().includes(q);
      return matchCat && matchSearch;
    });
  }, [menuItems, search, selectedCategory]);

  const getCartQty = (menuId) =>
    cart.items.find((entry) => entry.menu_id === menuId)?.quantity || 0;

  const handleAdd = async (item) => {
    if (!restaurant) return;
    const res = await addItem(item, restaurant);
    if (res?.error) {
      showToast(res.error, "error");
      return;
    }
    if (res?.conflict) {
      setCartConflict({ item, existingName: res.currentRestaurantName });
    } else {
      showToast(`Added ${item.food_name} to cart`, "success");
    }
  };

  return (
    <DashboardLayout role={ROLES.CUSTOMER}>
      {loading ? (
        <LoadingSpinner label="Loading restaurant menu..." />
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
      ) : !restaurant ? (
        <EmptyState
          title="Restaurant not found"
          description="The requested restaurant could not be found."
          actionLabel="Back to Restaurants"
          onAction={() => navigate("/customer/restaurants")}
        />
      ) : (
        <div className="space-y-6 pb-20">
          <Link
            to="/customer/restaurants"
            className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-600 hover:text-brand-600"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Restaurants
          </Link>

          {/* Restaurant Banner */}
          <div className="bg-white border border-slate-200/80 rounded-3xl overflow-hidden shadow-card">
            <div className="relative h-56 sm:h-64 bg-slate-100">
              <img
                src={
                  restaurant.image_url ||
                  getFallbackImage(restaurant.restaurant_name)
                }
                alt={restaurant.restaurant_name}
                onError={(e) => handleImageError(e, restaurant.restaurant_name)}
                className="w-full h-full object-cover"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-navy-950/80 via-navy-900/20 to-transparent" />
              <div className="absolute bottom-5 left-5 right-5 text-white flex flex-wrap items-end justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2.5 mb-2">
                    <StatusBadge
                      status={restaurant.is_open ? "OPEN" : "CLOSED"}
                    />
                    <span className="px-2.5 py-1 rounded-full bg-white/15 backdrop-blur-sm text-xs font-semibold">
                      {restaurant.cuisine}
                    </span>
                  </div>
                  <h1 className="text-2xl sm:text-3xl font-extrabold">
                    {restaurant.restaurant_name}
                  </h1>
                  <p className="text-xs sm:text-sm text-slate-200 mt-1 max-w-2xl">
                    {restaurant.description}
                  </p>
                </div>
                <div className="flex items-center gap-3 text-xs font-bold">
                  {restaurant.rating && (
                    <span className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-white/15 backdrop-blur-sm">
                      <Star className="h-4 w-4 text-amber-400 fill-amber-400" />
                      {restaurant.rating}
                    </span>
                  )}
                  <span className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-white/15 backdrop-blur-sm">
                    <Clock className="h-4 w-4 text-brand-400" />
                    {restaurant.delivery_time || "25-35 min"}
                  </span>
                </div>
              </div>
            </div>

            <div className="px-6 py-3.5 bg-slate-50 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
              <span className="inline-flex items-center gap-1.5">
                <MapPin className="h-4 w-4 text-brand-500" />
                {restaurant.address}
              </span>
              {restaurant.contact_number && (
                <span className="inline-flex items-center gap-1.5 font-semibold">
                  <Phone className="h-3.5 w-3.5 text-brand-500" />
                  {restaurant.contact_number}
                </span>
              )}
            </div>
          </div>

          {!restaurant.is_open && (
            <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-xs font-semibold text-amber-900">
              This restaurant is currently closed and not accepting orders.
            </div>
          )}

          {/* Menu Search & Filter */}
          <div className="space-y-3">
            <h2 className="text-xl font-extrabold text-navy-900">
              Available Menu ({filteredMenu.length})
            </h2>
            <SearchBar
              value={search}
              onChange={setSearch}
              placeholder="Search dishes in this menu..."
            />
            <CategoryFilter
              categories={categories}
              selectedCategory={selectedCategory}
              onSelectCategory={setSelectedCategory}
            />
          </div>

          {filteredMenu.length === 0 ? (
            <EmptyState
              title="No available dishes match your filter"
              description="Only currently available dishes are shown. Try clearing your search or category filter."
              actionLabel="Show All Available Dishes"
              onAction={() => {
                setSearch("");
                setSelectedCategory("All");
              }}
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
              {filteredMenu.map((item) => (
                <FoodCard
                  key={item.menu_id}
                  item={item}
                  isRestaurantOpen={restaurant.is_open}
                  quantityInCart={getCartQty(item.menu_id)}
                  onViewDetails={() => setSelectedFood(item)}
                  onAdd={() => handleAdd(item)}
                  onIncrement={() => updateQuantity(item.menu_id, 1)}
                  onDecrement={() => updateQuantity(item.menu_id, -1)}
                />
              ))}
            </div>
          )}
        </div>
      )}

      {/* Floating Cart Bar */}
      {totals.itemCount > 0 && (
        <div className="fixed bottom-4 left-1/2 -translate-x-1/2 z-30 w-[92%] max-w-xl">
          <div className="bg-navy-900 text-white rounded-2xl px-5 py-3.5 shadow-xl flex items-center justify-between gap-4 border border-slate-700">
            <div className="flex items-center gap-3">
              <div className="h-9 w-9 rounded-xl bg-brand-500 flex items-center justify-center">
                <ShoppingBag className="h-4 w-4" />
              </div>
              <div>
                <p className="text-xs text-slate-300">
                  {totals.itemCount} item(s) • {cart.restaurant?.restaurant_name}
                </p>
                <p className="text-sm font-extrabold tabular-nums">
                  {formatCurrency(totals.subtotal)} subtotal
                </p>
              </div>
            </div>
            <Link
              to="/customer/cart"
              className="px-4 py-2 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold transition"
            >
              View Cart
            </Link>
          </div>
        </div>
      )}

      {/* Food Item Detail Modal */}
      {selectedFood && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy-900/50 backdrop-blur-sm">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xl w-full max-w-md overflow-hidden">
            <div className="relative h-52 bg-slate-100">
              <img
                src={
                  selectedFood.image_url ||
                  getFallbackImage(selectedFood.food_name)
                }
                alt={selectedFood.food_name}
                onError={(e) => handleImageError(e, selectedFood.food_name)}
                className="w-full h-full object-cover"
              />
              <button
                type="button"
                onClick={() => setSelectedFood(null)}
                className="absolute top-3 right-3 p-1.5 rounded-full bg-white/90 text-navy-900 shadow-sm"
                aria-label="Close food details"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="p-5 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <span className="text-[11px] font-bold uppercase tracking-wider text-brand-600">
                    {selectedFood.category}
                  </span>
                  <h3 className="text-lg font-extrabold text-navy-900">
                    {selectedFood.food_name}
                  </h3>
                </div>
                <p className="text-lg font-extrabold text-navy-900 tabular-nums">
                  {formatCurrency(selectedFood.price)}
                </p>
              </div>
              <p className="text-sm text-slate-600 leading-relaxed">
                {selectedFood.description || "Freshly prepared to order."}
              </p>
              <div className="pt-2 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setSelectedFood(null)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-700"
                >
                  Close
                </button>
                {restaurant?.is_open && (
                  <button
                    type="button"
                    onClick={() => {
                      handleAdd(selectedFood);
                      setSelectedFood(null);
                    }}
                    className="px-4 py-2 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold"
                  >
                    Add to Cart
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      <ConfirmationModal
        isOpen={Boolean(cartConflict)}
        title="Start a new cart?"
        message={
          cartConflict
            ? `Your cart currently has items from ${cartConflict.existingName}. Clear it and add ${cartConflict.item.food_name} from ${restaurant.restaurant_name}?`
            : ""
        }
        confirmText="Replace Cart"
        variant="primary"
        onCancel={() => setCartConflict(null)}
        onConfirm={async () => {
          if (cartConflict) {
            const res = await replaceCartAndAdd(cartConflict.item, restaurant);
            if (res?.error) {
              showToast(res.error, "error");
            } else {
              showToast(
                `Added ${cartConflict.item.food_name} to new cart`,
                "success"
              );
            }
            setCartConflict(null);
          }
        }}
      />
    </DashboardLayout>
  );
}
