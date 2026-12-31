import { useEffect, useState } from "react";
import { Bike, Mail, MapPin, Phone, Save, User } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import LoadingSpinner from "../../components/LoadingSpinner";
import { ROLES } from "../../utils/constants";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../hooks/useToast";
import userService from "../../services/userService";

export default function DeliveryProfile() {
  const { refreshSession } = useAuth();
  const { showToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    name: "",
    email: "",
    phone: "",
    address: "",
    vehicle: "",
    is_available: true,
  });

  useEffect(() => {
    let mounted = true;
    userService
      .getProfile()
      .then((res) => {
        if (!mounted) return;
        const u = res.data?.user || {};
        setForm({
          name: u.name || "",
          email: u.email || "",
          phone: u.phone || "",
          address: u.address || "",
          vehicle: u.vehicle || "",
          is_available: u.is_available !== false,
        });
      })
      .catch((err) => {
        if (mounted) showToast(err?.message || "Failed to load profile", "error");
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [showToast]);

  const handleSave = async (e) => {
    e.preventDefault();
    if (saving) return;
    setSaving(true);
    try {
      await userService.updateProfile({
        name: form.name,
        phone: form.phone,
        address: form.address,
        vehicle: form.vehicle,
        is_available: Boolean(form.is_available),
      });
      await refreshSession();
      showToast("Delivery partner profile updated", "success");
    } catch (err) {
      showToast(err?.message || "Failed to save profile", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <DashboardLayout role={ROLES.DELIVERY_PARTNER}>
      {loading ? (
        <LoadingSpinner label="Loading partner profile..." />
      ) : (
        <div className="max-w-2xl space-y-6">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">
              Delivery Partner Profile
            </h1>
            <p className="text-sm text-slate-500">
              Manage your courier contact details, operating zone, and vehicle info.
            </p>
          </div>

          <form
            onSubmit={handleSave}
            className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-card space-y-4"
          >
            <div>
              <label className="flex items-center gap-1.5 text-xs font-bold text-slate-700 mb-1.5">
                <User className="h-3.5 w-3.5 text-brand-500" /> Full Name
              </label>
              <input
                type="text"
                required
                value={form.name}
                onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
              />
            </div>

            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="flex items-center gap-1.5 text-xs font-bold text-slate-700 mb-1.5">
                  <Mail className="h-3.5 w-3.5 text-brand-500" /> Email (Read-only)
                </label>
                <input
                  type="email"
                  disabled
                  value={form.email}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 bg-slate-50 text-slate-500 text-sm"
                />
              </div>

              <div>
                <label className="flex items-center gap-1.5 text-xs font-bold text-slate-700 mb-1.5">
                  <Phone className="h-3.5 w-3.5 text-brand-500" /> Phone
                </label>
                <input
                  type="tel"
                  required
                  value={form.phone}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, phone: e.target.value }))
                  }
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                />
              </div>
            </div>

            <div>
              <label className="flex items-center gap-1.5 text-xs font-bold text-slate-700 mb-1.5">
                <MapPin className="h-3.5 w-3.5 text-brand-500" /> Operating Area / Address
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

            <div>
              <label className="flex items-center gap-1.5 text-xs font-bold text-slate-700 mb-1.5">
                <Bike className="h-3.5 w-3.5 text-brand-500" /> Vehicle Details
              </label>
              <input
                type="text"
                value={form.vehicle}
                placeholder="e.g., Honda Activa 6G • KA-03-MZ-4421"
                onChange={(e) =>
                  setForm((p) => ({ ...p, vehicle: e.target.value }))
                }
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
              />
            </div>

            <label className="inline-flex items-center gap-2.5 text-sm font-bold text-navy-900 cursor-pointer pt-1">
              <input
                type="checkbox"
                checked={form.is_available}
                onChange={(e) =>
                  setForm((p) => ({ ...p, is_available: e.target.checked }))
                }
                className="rounded text-emerald-600 focus:ring-emerald-500"
              />
              Online &amp; Available for Delivery Assignments
            </label>

            <div className="pt-2">
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition shadow-sm disabled:opacity-60"
              >
                <Save className="h-4 w-4" />
                {saving ? "Saving..." : "Save Partner Profile"}
              </button>
            </div>
          </form>
        </div>
      )}
    </DashboardLayout>
  );
}
