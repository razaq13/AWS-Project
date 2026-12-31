import { useCallback, useEffect, useState } from "react";
import { AlertCircle } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import SearchBar from "../../components/SearchBar";
import CategoryFilter from "../../components/CategoryFilter";
import RestaurantCard from "../../components/RestaurantCard";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import { FOOD_FILTER_CATEGORIES, ROLES } from "../../utils/constants";
import restaurantService from "../../services/restaurantService";

export default function BrowseRestaurants() {
  const [restaurants, setRestaurants] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("All");
  const [openOnly, setOpenOnly] = useState(false);

  const loadRestaurants = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = { limit: 50 };
      if (category !== "All") params.cuisine = category;
      if (search.trim()) params.search = search.trim();
      if (openOnly) params.is_open = "true";

      const res = await restaurantService.listRestaurants(params);
      setRestaurants(res.data?.restaurants || []);
    } catch (err) {
      setError(err.message || "Unable to load restaurants.");
    } finally {
      setLoading(false);
    }
  }, [category, search, openOnly]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadRestaurants();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadRestaurants]);

  return (
    <DashboardLayout role={ROLES.CUSTOMER}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">
              Browse Restaurants
            </h1>
            <p className="text-sm text-slate-500">
              Explore live kitchens from DynamoDB and click any card to view its
              available menu.
            </p>
          </div>
          <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-xs font-bold text-navy-800 cursor-pointer">
            <input
              type="checkbox"
              checked={openOnly}
              onChange={(e) => setOpenOnly(e.target.checked)}
              className="rounded text-brand-500 focus:ring-brand-500"
            />
            Open Now Only
          </label>
        </div>

        <div className="space-y-3">
          <SearchBar
            value={search}
            onChange={setSearch}
            placeholder="Search by restaurant name, cuisine, or description..."
          />
          <CategoryFilter
            categories={FOOD_FILTER_CATEGORIES}
            selectedCategory={category}
            onSelectCategory={setCategory}
          />
        </div>

        {loading ? (
          <LoadingSpinner label="Loading restaurants..." />
        ) : error ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">{error}</p>
            <button
              type="button"
              onClick={loadRestaurants}
              className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
            >
              Retry
            </button>
          </div>
        ) : restaurants.length === 0 ? (
          <EmptyState
            title="No matching restaurants"
            description="Adjust your search query, cuisine filter, or open-now toggle."
            actionLabel="Reset Filters"
            onAction={() => {
              setSearch("");
              setCategory("All");
              setOpenOnly(false);
            }}
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
            {restaurants.map((restaurant) => (
              <RestaurantCard
                key={restaurant.restaurant_id}
                restaurant={restaurant}
              />
            ))}
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
