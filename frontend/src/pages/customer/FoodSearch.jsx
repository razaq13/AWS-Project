import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import SearchBar from "../../components/SearchBar";
import CategoryFilter from "../../components/CategoryFilter";
import FoodCard from "../../components/FoodCard";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import ConfirmationModal from "../../components/ConfirmationModal";
import { FOOD_FILTER_CATEGORIES, ROLES } from "../../utils/constants";
import restaurantService from "../../services/restaurantService";
import { useCart } from "../../hooks/useCart";
import { useToast } from "../../hooks/useToast";

export default function FoodSearch() {
  const { cart, addItem, replaceCartAndAdd, updateQuantity } = useCart();
  const { showToast } = useToast();

  const [restaurants, setRestaurants] = useState([]);
  const [menus, setMenus] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All");
  const [cartConflict, setCartConflict] = useState(null);

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const restRes = await restaurantService.listRestaurants({ limit: 50 });
      const restList = restRes.data?.restaurants || [];
      setRestaurants(restList);

      const menuResponses = await Promise.all(
        restList.map((r) =>
          restaurantService
            .getMenu(r.restaurant_id, { available_only: "true" })
            .then((res) => res.data?.menu || [])
            .catch(() => [])
        )
      );
      setMenus(menuResponses.flat());
    } catch (err) {
      setError(err.message || "Failed to load food catalog.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCatalog();
  }, [loadCatalog]);

  const filteredItems = useMemo(() => {
    const q = query.trim().toLowerCase();
    return menus.filter((item) => {
      const matchesCat = category === "All" || item.category === category;
      const rest = restaurants.find(
        (r) => r.restaurant_id === item.restaurant_id
      );
      const matchesQuery =
        !q ||
        item.food_name.toLowerCase().includes(q) ||
        (item.description || "").toLowerCase().includes(q) ||
        item.category.toLowerCase().includes(q) ||
        (rest?.restaurant_name || "").toLowerCase().includes(q);
      return matchesCat && matchesQuery;
    });
  }, [menus, restaurants, query, category]);

  const getCartQty = (menuId) =>
    cart.items.find((entry) => entry.menu_id === menuId)?.quantity || 0;

  const handleAdd = async (item) => {
    const rest = restaurants.find((r) => r.restaurant_id === item.restaurant_id);
    if (!rest) return;
    const res = await addItem(item, rest);
    if (res?.error) {
      showToast(res.error, "error");
      return;
    }
    if (res?.conflict) {
      setCartConflict({ item, rest, existingName: res.currentRestaurantName });
    } else {
      showToast(`Added ${item.food_name} to cart`, "success");
    }
  };

  return (
    <DashboardLayout role={ROLES.CUSTOMER}>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-extrabold text-navy-900">Food Search</h1>
          <p className="text-sm text-slate-500">
            Search available dishes across all active DynamoDB restaurants.
          </p>
        </div>

        <div className="space-y-3">
          <SearchBar
            value={query}
            onChange={setQuery}
            placeholder="Search biryani, pizza, burger, curry, or restaurant..."
          />
          <CategoryFilter
            categories={FOOD_FILTER_CATEGORIES}
            selectedCategory={category}
            onSelectCategory={setCategory}
          />
        </div>

        {loading ? (
          <LoadingSpinner label="Searching available dishes..." />
        ) : error ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">{error}</p>
            <button
              type="button"
              onClick={loadCatalog}
              className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
            >
              Retry
            </button>
          </div>
        ) : filteredItems.length === 0 ? (
          <EmptyState
            title="No available dishes found"
            description="Try a different keyword or reset your category filter."
            actionLabel="Reset Filters"
            onAction={() => {
              setQuery("");
              setCategory("All");
            }}
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
            {filteredItems.map((item) => {
              const rest = restaurants.find(
                (r) => r.restaurant_id === item.restaurant_id
              );
              return (
                <FoodCard
                  key={item.menu_id}
                  item={item}
                  restaurantName={rest?.restaurant_name}
                  isRestaurantOpen={rest?.is_open ?? true}
                  quantityInCart={getCartQty(item.menu_id)}
                  onAdd={() => handleAdd(item)}
                  onIncrement={() => updateQuantity(item.menu_id, 1)}
                  onDecrement={() => updateQuantity(item.menu_id, -1)}
                />
              );
            })}
          </div>
        )}
      </div>

      <ConfirmationModal
        isOpen={Boolean(cartConflict)}
        title="Replace cart items?"
        message={
          cartConflict
            ? `Your cart has items from ${cartConflict.existingName}. Replace it with ${cartConflict.item.food_name} from ${cartConflict.rest.restaurant_name}?`
            : ""
        }
        confirmText="Replace Cart"
        variant="primary"
        onCancel={() => setCartConflict(null)}
        onConfirm={async () => {
          if (cartConflict) {
            const res = await replaceCartAndAdd(cartConflict.item, cartConflict.rest);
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
