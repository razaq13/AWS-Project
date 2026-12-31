import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Bike,
  ChefHat,
  Clock,
  Cloud,
  Flame,
  ShieldCheck,
  Sparkles,
  Store,
  User,
} from "lucide-react";
import PublicLayout from "../../layouts/PublicLayout";
import SearchBar from "../../components/SearchBar";
import CategoryFilter from "../../components/CategoryFilter";
import RestaurantCard from "../../components/RestaurantCard";
import FoodCard from "../../components/FoodCard";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import ConfirmationModal from "../../components/ConfirmationModal";
import { FOOD_FILTER_CATEGORIES } from "../../utils/constants";
import restaurantService from "../../services/restaurantService";
import { handleImageError } from "../../utils/formatters";
import { useCart } from "../../hooks/useCart";
import { useToast } from "../../hooks/useToast";

export default function LandingPage() {
  const { cart, addItem, replaceCartAndAdd, updateQuantity } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [restaurants, setRestaurants] = useState([]);
  const [menus, setMenus] = useState([]);
  const [loadingCatalog, setLoadingCatalog] = useState(true);

  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("All");
  const [cartConflict, setCartConflict] = useState(null);

  useEffect(() => {
    let mounted = true;
    async function fetchCatalog() {
      setLoadingCatalog(true);
      try {
        const restRes = await restaurantService.listRestaurants({ limit: 20 });
        const restList = restRes.data?.restaurants || [];
        if (!mounted) return;
        setRestaurants(restList);

        const menuArrays = await Promise.all(
          restList.slice(0, 6).map((r) =>
            restaurantService
              .getMenu(r.restaurant_id, { available_only: "true" })
              .then((res) => res.data?.menu || [])
              .catch(() => [])
          )
        );
        if (mounted) setMenus(menuArrays.flat());
      } catch {
        if (mounted) {
          setRestaurants([]);
          setMenus([]);
        }
      } finally {
        if (mounted) setLoadingCatalog(false);
      }
    }
    fetchCatalog();
    return () => {
      mounted = false;
    };
  }, []);

  const filteredRestaurants = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return restaurants.filter((rest) => {
      const matchesQuery =
        !q ||
        rest.restaurant_name.toLowerCase().includes(q) ||
        rest.cuisine.toLowerCase().includes(q) ||
        (rest.description || "").toLowerCase().includes(q);
      const matchesCategory =
        selectedCategory === "All" ||
        rest.cuisine.toLowerCase() === selectedCategory.toLowerCase() ||
        menus.some(
          (m) =>
            m.restaurant_id === rest.restaurant_id &&
            m.category === selectedCategory
        );
      return matchesQuery && matchesCategory;
    });
  }, [restaurants, menus, searchQuery, selectedCategory]);

  const featuredFoods = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return menus
      .filter((item) => {
        const matchesCat =
          selectedCategory === "All" || item.category === selectedCategory;
        const matchesQuery =
          !q ||
          item.food_name.toLowerCase().includes(q) ||
          item.category.toLowerCase().includes(q);
        return matchesCat && matchesQuery;
      })
      .slice(0, 8);
  }, [menus, searchQuery, selectedCategory]);

  const getCartQty = (menuId) =>
    cart.items.find((entry) => entry.menu_id === menuId)?.quantity || 0;

  const handleAddFood = async (item) => {
    const restaurant = restaurants.find(
      (r) => r.restaurant_id === item.restaurant_id
    );
    if (!restaurant) return;
    const result = await addItem(item, restaurant);
    if (result?.error) {
      showToast(result.error, "error");
      return;
    }
    if (result?.conflict) {
      setCartConflict({
        item,
        restaurant,
        existingName: result.currentRestaurantName,
      });
    } else {
      showToast(`Added ${item.food_name} to cart`, "success");
    }
  };

  return (
    <PublicLayout>
      {/* Hero Section */}
      <section className="relative overflow-hidden bg-navy-900 text-white">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,_rgba(249,115,22,0.28),_transparent_55%)]" />
        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 lg:py-20 grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/10 border border-white/15 text-xs font-bold text-brand-300">
              <Sparkles className="h-3.5 w-3.5 text-brand-400" />
              Powered by Flask, React &amp; AWS Cloud Architecture
            </span>

            <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight leading-tight">
              Crave-worthy meals, delivered{" "}
              <span className="text-brand-400">fresh &amp; fast</span> to your
              doorstep.
            </h1>

            <p className="text-slate-300 text-base sm:text-lg max-w-2xl leading-relaxed">
              Order from top neighborhood kitchens, manage restaurant menus and
              availability in DynamoDB, or handle deliveries in one unified
              platform.
            </p>

            <div className="bg-white/10 backdrop-blur-md p-2.5 rounded-2xl border border-white/15 flex flex-col sm:flex-row gap-2.5 max-w-xl">
              <SearchBar
                value={searchQuery}
                onChange={setSearchQuery}
                placeholder="Search biryani, woodfire pizza, or kitchen..."
              />
              <button
                type="button"
                onClick={() => navigate("/customer/restaurants")}
                className="px-6 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold whitespace-nowrap transition shadow-sm"
              >
                Explore Menus
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-6 pt-2 text-xs text-slate-300">
              <span className="inline-flex items-center gap-1.5">
                <Clock className="h-4 w-4 text-brand-400" />
                Avg 25 min delivery
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Flame className="h-4 w-4 text-brand-400" />
                Live DynamoDB menus
              </span>
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="h-4 w-4 text-emerald-400" />
                Role-based dashboards
              </span>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div className="relative rounded-3xl overflow-hidden border border-white/10 shadow-2xl">
              <img
                src="https://images.unsplash.com/photo-1504674900247-0877df9cc836?auto=format&fit=crop&w=1000&q=80"
                alt="Freshly prepared gourmet meal spread"
                onError={(e) => handleImageError(e, "CraveCloud Kitchens")}
                className="w-full h-72 sm:h-96 object-cover"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-navy-950/80 via-transparent to-transparent" />
              <div className="absolute bottom-4 left-4 right-4 bg-white/95 backdrop-blur-md text-navy-900 rounded-2xl p-4 flex items-center justify-between gap-3">
                <div>
                  <p className="text-[11px] font-bold uppercase tracking-wider text-brand-600">
                    Role-Protected Platform
                  </p>
                  <p className="text-sm font-extrabold">
                    Sign In for Customer, Restaurant &amp; Delivery Portals
                  </p>
                </div>
                <Link
                  to="/login"
                  className="px-3.5 py-2 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold shrink-0 transition"
                >
                  Sign In
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Food Categories */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-10 pb-4">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="text-xl font-extrabold text-navy-900">
              Browse by Food Category
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Filter restaurants and available dishes instantly
            </p>
          </div>
          {selectedCategory !== "All" && (
            <button
              type="button"
              onClick={() => setSelectedCategory("All")}
              className="text-xs font-bold text-brand-600 hover:underline"
            >
              Reset Filter
            </button>
          )}
        </div>
        <CategoryFilter
          categories={FOOD_FILTER_CATEGORIES}
          selectedCategory={selectedCategory}
          onSelectCategory={setSelectedCategory}
        />
      </section>

      {/* Popular Restaurants */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex items-center justify-between mb-5">
          <div>
            <h2 className="text-2xl font-extrabold text-navy-900">
              Popular Restaurants
            </h2>
            <p className="text-sm text-slate-500">
              Live kitchens loaded from the Flask + DynamoDB API
            </p>
          </div>
          <Link
            to="/customer/restaurants"
            className="inline-flex items-center gap-1.5 text-sm font-bold text-brand-600 hover:text-brand-700"
          >
            View All <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        {loadingCatalog ? (
          <LoadingSpinner label="Loading restaurants..." />
        ) : filteredRestaurants.length === 0 ? (
          <EmptyState
            title="No restaurants available"
            description="Start the Flask backend (with seeded DynamoDB tables) or adjust your filters."
            actionLabel="Reset Filters"
            onAction={() => {
              setSearchQuery("");
              setSelectedCategory("All");
            }}
          />
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredRestaurants.map((restaurant) => (
              <RestaurantCard
                key={restaurant.restaurant_id}
                restaurant={restaurant}
              />
            ))}
          </div>
        )}
      </section>

      {/* Featured Food Items */}
      {featuredFoods.length > 0 && (
        <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="text-2xl font-extrabold text-navy-900">
                Available Dishes
              </h2>
              <p className="text-sm text-slate-500">
                Currently available menu items ready to add to your cart
              </p>
            </div>
            <Link
              to="/customer/search"
              className="inline-flex items-center gap-1.5 text-sm font-bold text-brand-600 hover:text-brand-700"
            >
              Search Full Menu <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {featuredFoods.map((item) => {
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
                  onAdd={() => handleAddFood(item)}
                  onIncrement={() => updateQuantity(item.menu_id, 1)}
                  onDecrement={() => updateQuantity(item.menu_id, -1)}
                />
              );
            })}
          </div>
        </section>
      )}

      {/* About / Three-Sided Platform Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="bg-white border border-slate-200/80 rounded-3xl p-8 sm:p-10 shadow-card">
          <div className="max-w-2xl mb-8">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-brand-600">
              <Cloud className="h-4 w-4" />
              Three-Sided Cloud Ecosystem
            </span>
            <h2 className="text-2xl sm:text-3xl font-extrabold text-navy-900 mt-2">
              Built for Customers, Restaurants, and Delivery Partners
            </h2>
            <p className="text-sm text-slate-600 mt-2 leading-relaxed">
              Every role has a dedicated, JWT-protected workspace backed by
              Amazon DynamoDB.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="p-6 rounded-2xl bg-cream border border-brand-100">
              <div className="h-11 w-11 rounded-xl bg-brand-500 text-white flex items-center justify-center mb-4">
                <User className="h-5 w-5" />
              </div>
              <h3 className="text-lg font-bold text-navy-900">Customers</h3>
              <p className="text-sm text-slate-600 mt-1.5 leading-relaxed">
                Discover curated restaurants, browse live menus, and add
                available dishes to your cart.
              </p>
              <Link
                to="/customer/dashboard"
                className="inline-flex items-center gap-1 text-xs font-bold text-brand-600 mt-4 hover:underline"
              >
                Customer Portal <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>

            <div className="p-6 rounded-2xl bg-cream border border-brand-100">
              <div className="h-11 w-11 rounded-xl bg-navy-900 text-white flex items-center justify-center mb-4">
                <Store className="h-5 w-5" />
              </div>
              <h3 className="text-lg font-bold text-navy-900">Restaurants</h3>
              <p className="text-sm text-slate-600 mt-1.5 leading-relaxed">
                Manage menus, toggle item availability, accept incoming orders,
                and control storefront hours.
              </p>
              <Link
                to="/restaurant/dashboard"
                className="inline-flex items-center gap-1 text-xs font-bold text-brand-600 mt-4 hover:underline"
              >
                Restaurant Portal <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>

            <div className="p-6 rounded-2xl bg-cream border border-brand-100">
              <div className="h-11 w-11 rounded-xl bg-emerald-600 text-white flex items-center justify-center mb-4">
                <Bike className="h-5 w-5" />
              </div>
              <h3 className="text-lg font-bold text-navy-900">
                Delivery Partners
              </h3>
              <p className="text-sm text-slate-600 mt-1.5 leading-relaxed">
                Claim ready pickups, view restaurant and drop-off addresses, and
                update delivery milestones.
              </p>
              <Link
                to="/delivery/dashboard"
                className="inline-flex items-center gap-1 text-xs font-bold text-brand-600 mt-4 hover:underline"
              >
                Delivery Portal <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>

          <div className="mt-6 flex items-center gap-2 text-xs text-slate-500">
            <ChefHat className="h-4 w-4 text-brand-500" />
            <span>
              All customer, restaurant, delivery, and admin workflows are
              backed by the Flask REST API and Amazon DynamoDB.
            </span>
          </div>
        </div>
      </section>

      <ConfirmationModal
        isOpen={Boolean(cartConflict)}
        title="Replace cart items?"
        message={
          cartConflict
            ? `Your cart currently contains items from ${cartConflict.existingName}. Replace your cart with ${cartConflict.item.food_name} from ${cartConflict.restaurant.restaurant_name}?`
            : ""
        }
        confirmText="Replace Cart"
        variant="primary"
        onCancel={() => setCartConflict(null)}
        onConfirm={async () => {
          if (cartConflict) {
            const res = await replaceCartAndAdd(
              cartConflict.item,
              cartConflict.restaurant
            );
            if (res?.error) {
              showToast(res.error, "error");
            } else {
              showToast(
                `Started new cart from ${cartConflict.restaurant.restaurant_name}`,
                "success"
              );
            }
            setCartConflict(null);
          }
        }}
      />
    </PublicLayout>
  );
}
