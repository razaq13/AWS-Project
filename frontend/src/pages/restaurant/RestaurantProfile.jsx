import { useCallback, useEffect, useState } from "react";
import { AlertCircle, Loader2, Save, Store } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import LoadingSpinner from "../../components/LoadingSpinner";
import { FOOD_CATEGORY_LIST, ROLES } from "../../utils/constants";
import restaurantService from "../../services/restaurantService";
import { useToast } from "../../hooks/useToast";
import { getFallbackImage, handleImageError } from "../../utils/formatters";

const EMPTY_PROFILE = {
  restaurant_name: "",
  cuisine: "North Indian",
  description: "",
  address: "",
  contact_number: "",
  image_url: "",
  is_open: true,
};

export default function RestaurantProfile() {
  const { showToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [restaurantId, setRestaurantId] = useState(null);
  const [form, setForm] = useState(EMPTY_PROFILE);
  const [saving, setSaving] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});

  const loadProfile = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await restaurantService.getOwnerDashboard();
      const rest = res.data?.restaurant;
      if (rest) {
        setRestaurantId(rest.restaurant_id);
        setForm({
          restaurant_name: rest.restaurant_name || "",
          cuisine: rest.cuisine || "North Indian",
          description: rest.description || "",
          address: rest.address || "",
          contact_number: rest.contact_number || "",
          image_url: rest.image_url || "",
          is_open: Boolean(rest.is_open),
        });
      } else {
        setRestaurantId(null);
        setForm(EMPTY_PROFILE);
      }
    } catch (err) {
      setError(err.message || "Failed to load restaurant profile.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setFieldErrors({});
    try {
      const payload = {
        restaurant_name: form.restaurant_name.trim(),
        cuisine: form.cuisine,
        description: form.description.trim(),
        address: form.address.trim(),
        contact_number: form.contact_number.trim(),
        image_url: form.image_url.trim(),
        is_open: Boolean(form.is_open),
      };

      if (restaurantId) {
        await restaurantService.updateRestaurant(restaurantId, payload);
        showToast("Restaurant profile updated", "success");
      } else {
        await restaurantService.createRestaurant(payload);
        showToast("Restaurant profile created!", "success");
      }
      await loadProfile();
    } catch (err) {
      setFieldErrors(err.errors || {});
      showToast(err.message || "Failed to save restaurant profile", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <DashboardLayout role={ROLES.RESTAURANT}>
      {loading ? (
        <LoadingSpinner label="Loading restaurant profile..." />
      ) : error ? (
        <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
          <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
          <p className="text-sm font-semibold text-red-800">{error}</p>
          <button
            type="button"
            onClick={loadProfile}
            className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
          >
            Retry
          </button>
        </div>
      ) : (
        <div className="max-w-2xl space-y-6">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">
              {restaurantId
                ? "Restaurant Profile & Settings"
                : "Create Restaurant Profile"}
            </h1>
            <p className="text-sm text-slate-500">
              Update kitchen branding, pickup address, contact number, cuisine
              tag, and opening status in DynamoDB.
            </p>
          </div>

          <form
            onSubmit={handleSave}
            className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-card space-y-4"
          >
            <div className="h-44 rounded-xl overflow-hidden bg-slate-100 border border-slate-200">
              <img
                src={
                  form.image_url ||
                  getFallbackImage(form.restaurant_name || "Your Restaurant")
                }
                alt={form.restaurant_name || "Restaurant cover"}
                onError={(e) =>
                  handleImageError(e, form.restaurant_name || "Your Restaurant")
                }
                className="h-full w-full object-cover"
              />
            </div>

            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="flex items-center gap-1.5 text-xs font-bold text-slate-700 mb-1.5">
                  <Store className="h-3.5 w-3.5 text-brand-500" /> Restaurant
                  Name
                </label>
                <input
                  type="text"
                  required
                  value={form.restaurant_name}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, restaurant_name: e.target.value }))
                  }
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                />
                {fieldErrors?.restaurant_name && (
                  <p className="text-[11px] text-red-600 mt-1">
                    {fieldErrors.restaurant_name[0]}
                  </p>
                )}
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  Primary Cuisine
                </label>
                <select
                  value={form.cuisine}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, cuisine: e.target.value }))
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
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                Description
              </label>
              <textarea
                rows={3}
                required
                value={form.description}
                onChange={(e) =>
                  setForm((p) => ({ ...p, description: e.target.value }))
                }
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                Restaurant Pickup Address
              </label>
              <input
                type="text"
                required
                value={form.address}
                onChange={(e) =>
                  setForm((p) => ({ ...p, address: e.target.value }))
                }
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
              />
            </div>

            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  Contact Number
                </label>
                <input
                  type="tel"
                  value={form.contact_number}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, contact_number: e.target.value }))
                  }
                  placeholder="+91 98201 11223"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                />
                {fieldErrors?.contact_number && (
                  <p className="text-[11px] text-red-600 mt-1">
                    {fieldErrors.contact_number[0]}
                  </p>
                )}
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  Cover Image URL (HTTP/HTTPS)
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
            </div>

            <label className="inline-flex items-center gap-2.5 text-sm font-bold text-navy-900 cursor-pointer pt-1">
              <input
                type="checkbox"
                checked={form.is_open}
                onChange={(e) =>
                  setForm((p) => ({ ...p, is_open: e.target.checked }))
                }
                className="rounded text-brand-500 focus:ring-brand-500"
              />
              Storefront Open for Customer Orders
            </label>

            <div className="pt-2">
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition shadow-sm disabled:opacity-60"
              >
                {saving ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Save className="h-4 w-4" />
                )}
                {restaurantId ? "Save Restaurant Settings" : "Create Restaurant"}
              </button>
            </div>
          </form>
        </div>
      )}
    </DashboardLayout>
  );
}
