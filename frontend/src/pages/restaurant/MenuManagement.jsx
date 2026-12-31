import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, Edit3, Loader2, Plus, Trash2, Utensils, X } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import SearchBar from "../../components/SearchBar";
import CategoryFilter from "../../components/CategoryFilter";
import StatusBadge from "../../components/StatusBadge";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import ConfirmationModal from "../../components/ConfirmationModal";
import {
  AVAILABILITY_OPTIONS,
  AVAILABILITY_STATUS,
  FOOD_CATEGORY_LIST,
  FOOD_FILTER_CATEGORIES,
  ROLES,
} from "../../utils/constants";
import restaurantService from "../../services/restaurantService";
import { useToast } from "../../hooks/useToast";
import {
  formatCurrency,
  getFallbackImage,
  handleImageError,
} from "../../utils/formatters";

const EMPTY_FORM = {
  food_name: "",
  description: "",
  category: "North Indian",
  price: "",
  image_url: "",
  availability_status: AVAILABILITY_STATUS.AVAILABLE,
};

export default function MenuManagement() {
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [restaurant, setRestaurant] = useState(null);
  const [menus, setMenus] = useState([]);

  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("All");

  const [modalOpen, setModalOpen] = useState(false);
  const [editingItem, setEditingItem] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formError, setFormError] = useState("");
  const [fieldErrors, setFieldErrors] = useState({});
  const [saving, setSaving] = useState(false);

  const [itemToDelete, setItemToDelete] = useState(null);

  const loadMenu = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await restaurantService.getOwnerMenu();
      setRestaurant(res.data?.restaurant || null);
      setMenus(res.data?.menu || []);
    } catch (err) {
      if (err.status === 404) {
        setRestaurant(null);
        setMenus([]);
      } else {
        setError(err.message || "Failed to load restaurant menu.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMenu();
  }, [loadMenu]);

  const filteredMenus = useMemo(() => {
    const q = search.trim().toLowerCase();
    return menus.filter((item) => {
      const matchCat = category === "All" || item.category === category;
      const matchSearch =
        !q ||
        item.food_name.toLowerCase().includes(q) ||
        (item.description || "").toLowerCase().includes(q);
      return matchCat && matchSearch;
    });
  }, [menus, search, category]);

  const openAddModal = () => {
    setEditingItem(null);
    setForm(EMPTY_FORM);
    setFormError("");
    setFieldErrors({});
    setModalOpen(true);
  };

  const openEditModal = (item) => {
    setEditingItem(item);
    setForm({
      food_name: item.food_name,
      description: item.description || "",
      category: item.category,
      price: String(item.price),
      image_url: item.image_url || "",
      availability_status:
        item.availability_status ||
        (item.availability ? "AVAILABLE" : "UNAVAILABLE"),
    });
    setFormError("");
    setFieldErrors({});
    setModalOpen(true);
  };

  const handleSaveFood = async (e) => {
    e.preventDefault();
    setFormError("");
    setFieldErrors({});

    if (!form.food_name.trim() || Number(form.price) <= 0) {
      setFormError("Food name is required and price must be greater than zero.");
      return;
    }

    setSaving(true);
    try {
      const payload = {
        food_name: form.food_name.trim(),
        description: form.description.trim(),
        category: form.category,
        price: Number(form.price),
        image_url: form.image_url.trim(),
        availability_status: form.availability_status,
      };

      if (editingItem) {
        await restaurantService.updateMenuItem(editingItem.menu_id, payload);
        showToast(`Updated ${payload.food_name}`, "success");
      } else {
        await restaurantService.addMenuItem(restaurant.restaurant_id, payload);
        showToast(`Added ${payload.food_name} to menu`, "success");
      }
      setModalOpen(false);
      await loadMenu();
    } catch (err) {
      setFormError(err.message || "Failed to save food item.");
      setFieldErrors(err.errors || {});
    } finally {
      setSaving(false);
    }
  };

  const handleAvailabilityChange = async (item, nextStatus) => {
    try {
      await restaurantService.updateMenuAvailability(item.menu_id, {
        availability_status: nextStatus,
      });
      showToast(
        `${item.food_name} marked ${nextStatus.replace(/_/g, " ").toLowerCase()}`,
        "info"
      );
      await loadMenu();
    } catch (err) {
      showToast(err.message || "Failed to update availability", "error");
    }
  };

  const handleConfirmDelete = async () => {
    if (!itemToDelete) return;
    try {
      await restaurantService.deleteMenuItem(itemToDelete.menu_id);
      showToast(`Deleted ${itemToDelete.food_name}`, "warning");
      setItemToDelete(null);
      await loadMenu();
    } catch (err) {
      showToast(err.message || "Failed to delete menu item", "error");
    }
  };

  return (
    <DashboardLayout role={ROLES.RESTAURANT}>
      {loading ? (
        <LoadingSpinner label="Loading menu items..." />
      ) : error ? (
        <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
          <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
          <p className="text-sm font-semibold text-red-800">{error}</p>
          <button
            type="button"
            onClick={loadMenu}
            className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
          >
            Retry
          </button>
        </div>
      ) : !restaurant ? (
        <EmptyState
          icon={Utensils}
          title="Create your restaurant first"
          description="Set up your restaurant profile before adding menu items."
          actionLabel="Go to Restaurant Profile"
          onAction={() => navigate("/restaurant/profile")}
        />
      ) : (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="text-2xl font-extrabold text-navy-900">
                Menu Management
              </h1>
              <p className="text-sm text-slate-500">
                Manage dishes, pricing, images, and live availability for{" "}
                {restaurant.restaurant_name}.
              </p>
            </div>
            <button
              type="button"
              onClick={openAddModal}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition shadow-sm"
            >
              <Plus className="h-4 w-4" />
              Add New Food
            </button>
          </div>

          <div className="space-y-3">
            <SearchBar
              value={search}
              onChange={setSearch}
              placeholder="Search menu items..."
            />
            <CategoryFilter
              categories={FOOD_FILTER_CATEGORIES}
              selectedCategory={category}
              onSelectCategory={setCategory}
            />
          </div>

          {filteredMenus.length === 0 ? (
            <EmptyState
              icon={Utensils}
              title="No menu items found"
              description="Add a new dish or reset your search/category filters."
              actionLabel="Add New Food"
              onAction={openAddModal}
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filteredMenus.map((item) => {
                const status =
                  item.availability_status ||
                  (item.availability ? "AVAILABLE" : "UNAVAILABLE");
                return (
                  <div
                    key={item.menu_id}
                    className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-card flex gap-4"
                  >
                    <img
                      src={item.image_url || getFallbackImage(item.food_name)}
                      alt={item.food_name}
                      onError={(e) => handleImageError(e, item.food_name)}
                      className="h-24 w-24 rounded-xl object-cover shrink-0 bg-slate-100"
                    />
                    <div className="flex-1 min-w-0 flex flex-col justify-between">
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <h3 className="text-sm font-bold text-navy-900 truncate">
                            {item.food_name}
                          </h3>
                          <StatusBadge status={status} />
                        </div>
                        <p className="text-xs text-slate-500 mt-1 line-clamp-2">
                          {item.description}
                        </p>
                      </div>

                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-extrabold text-navy-900 tabular-nums">
                          {formatCurrency(item.price)} •{" "}
                          <span className="text-xs font-semibold text-slate-500">
                            {item.category}
                          </span>
                        </span>

                        <div className="flex items-center gap-1.5">
                          <select
                            aria-label={`Availability for ${item.food_name}`}
                            value={status}
                            onChange={(e) =>
                              handleAvailabilityChange(item, e.target.value)
                            }
                            className="px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 bg-white focus:outline-none focus:border-brand-500"
                          >
                            {AVAILABILITY_OPTIONS.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </select>
                          <button
                            type="button"
                            onClick={() => openEditModal(item)}
                            className="p-1.5 rounded-lg border border-slate-200 text-slate-600 hover:text-brand-600 hover:border-brand-300"
                            aria-label="Edit food item"
                          >
                            <Edit3 className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setItemToDelete(item)}
                            className="p-1.5 rounded-lg border border-slate-200 text-slate-600 hover:text-red-600 hover:border-red-300"
                            aria-label="Delete food item"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Add / Edit Food Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy-900/50 backdrop-blur-sm">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xl w-full max-w-lg p-6">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <h2 className="text-lg font-extrabold text-navy-900">
                {editingItem ? "Edit Food Item" : "Add New Food"}
              </h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="p-1 rounded-lg text-slate-400 hover:text-slate-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {formError && (
              <div className="mt-3 p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800 font-medium">
                {formError}
              </div>
            )}

            <form onSubmit={handleSaveFood} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  Food Name
                </label>
                <input
                  type="text"
                  required
                  value={form.food_name}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, food_name: e.target.value }))
                  }
                  placeholder="e.g., Hyderabadi Paneer Biryani"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                />
                {fieldErrors?.food_name && (
                  <p className="text-[11px] text-red-600 mt-1">
                    {fieldErrors.food_name[0]}
                  </p>
                )}
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Category
                  </label>
                  <select
                    value={form.category}
                    onChange={(e) =>
                      setForm((p) => ({ ...p, category: e.target.value }))
                    }
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  >
                    {FOOD_CATEGORY_LIST.map((cat) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Price (INR)
                  </label>
                  <input
                    type="number"
                    required
                    min="1"
                    step="0.01"
                    value={form.price}
                    onChange={(e) =>
                      setForm((p) => ({ ...p, price: e.target.value }))
                    }
                    placeholder="299"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  />
                  {fieldErrors?.price && (
                    <p className="text-[11px] text-red-600 mt-1">
                      {fieldErrors.price[0]}
                    </p>
                  )}
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  Description
                </label>
                <textarea
                  rows={2}
                  value={form.description}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, description: e.target.value }))
                  }
                  placeholder="Short appetizing description..."
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Image URL (HTTP/HTTPS)
                  </label>
                  <input
                    type="url"
                    value={form.image_url}
                    onChange={(e) =>
                      setForm((p) => ({ ...p, image_url: e.target.value }))
                    }
                    placeholder="https://images.unsplash.com/..."
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  />
                  {fieldErrors?.image_url && (
                    <p className="text-[11px] text-red-600 mt-1">
                      {fieldErrors.image_url[0]}
                    </p>
                  )}
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Availability
                  </label>
                  <select
                    value={form.availability_status}
                    onChange={(e) =>
                      setForm((p) => ({
                        ...p,
                        availability_status: e.target.value,
                      }))
                    }
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  >
                    {AVAILABILITY_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="pt-2 flex justify-end gap-2.5">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex items-center gap-2 px-5 py-2 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition disabled:opacity-60"
                >
                  {saving && <Loader2 className="h-4 w-4 animate-spin" />}
                  {editingItem ? "Save Changes" : "Add Dish"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ConfirmationModal
        isOpen={Boolean(itemToDelete)}
        title="Delete food item?"
        message={
          itemToDelete
            ? `Permanently delete "${itemToDelete.food_name}" from your menu?`
            : ""
        }
        confirmText="Delete Item"
        variant="danger"
        onCancel={() => setItemToDelete(null)}
        onConfirm={handleConfirmDelete}
      />
    </DashboardLayout>
  );
}
