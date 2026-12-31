import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  Bike,
  Loader2,
  Lock,
  Mail,
  MapPin,
  Phone,
  Store,
  User,
} from "lucide-react";
import PublicLayout from "../../layouts/PublicLayout";
import { FOOD_CATEGORY_LIST, ROLES, ROLE_LABELS } from "../../utils/constants";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../hooks/useToast";

const INITIAL_FORM = {
  name: "",
  owner_name: "",
  restaurant_name: "",
  cuisine: "North Indian",
  email: "",
  phone: "",
  address: "",
  restaurant_address: "",
  password: "",
  confirm_password: "",
};

export default function RegisterPage() {
  const { registerCustomer, registerRestaurant, registerDelivery } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [roleTab, setRoleTab] = useState(ROLES.CUSTOMER);
  const [form, setForm] = useState(INITIAL_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [fieldErrors, setFieldErrors] = useState({});

  const updateField = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setFieldErrors({});

    if (form.password !== form.confirm_password) {
      setFieldErrors({
        confirm_password: ["Password and confirm password do not match."],
      });
      return;
    }

    setSubmitting(true);
    try {
      if (roleTab === ROLES.CUSTOMER) {
        await registerCustomer({
          name: form.name,
          email: form.email,
          phone: form.phone,
          address: form.address,
          password: form.password,
          confirm_password: form.confirm_password,
        });
      } else if (roleTab === ROLES.RESTAURANT) {
        await registerRestaurant({
          owner_name: form.owner_name,
          restaurant_name: form.restaurant_name,
          cuisine: form.cuisine,
          restaurant_address: form.restaurant_address,
          email: form.email,
          phone: form.phone,
          password: form.password,
          confirm_password: form.confirm_password,
        });
      } else {
        await registerDelivery({
          name: form.name,
          email: form.email,
          phone: form.phone,
          address: form.address,
          password: form.password,
          confirm_password: form.confirm_password,
        });
      }

      showToast(
        `${ROLE_LABELS[roleTab]} account created! Please sign in.`,
        "success"
      );
      navigate("/login");
    } catch (err) {
      setErrorMsg(err.message || "Registration failed.");
      setFieldErrors(err.errors || {});
    } finally {
      setSubmitting(false);
    }
  };

  const renderFieldError = (field) => {
    const msgs = fieldErrors?.[field];
    if (!msgs || msgs.length === 0) return null;
    return <p className="text-[11px] font-semibold text-red-600 mt-1">{msgs[0]}</p>;
  };

  return (
    <PublicLayout>
      <div className="max-w-2xl mx-auto px-4 sm:px-6 py-12">
        <div className="bg-white border border-slate-200/80 rounded-3xl p-8 sm:p-10 shadow-soft">
          <h1 className="text-2xl font-extrabold text-navy-900">
            Create your CraveCloud account
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Select your account type below. Roles are strictly assigned by the
            backend registration endpoint.
          </p>

          {/* Role Registration Tabs */}
          <div className="mt-6 grid grid-cols-3 gap-2">
            {[
              { role: ROLES.CUSTOMER, label: "Customer", icon: User },
              { role: ROLES.RESTAURANT, label: "Restaurant", icon: Store },
              { role: ROLES.DELIVERY_PARTNER, label: "Delivery", icon: Bike },
            ].map(({ role, label, icon: Icon }) => (
              <button
                key={role}
                type="button"
                onClick={() => {
                  setRoleTab(role);
                  setErrorMsg("");
                  setFieldErrors({});
                }}
                className={`flex items-center justify-center gap-1.5 py-2.5 px-3 rounded-xl border text-xs font-bold transition ${
                  roleTab === role
                    ? "bg-brand-50 border-brand-500 text-brand-700"
                    : "bg-white border-slate-200 text-slate-600 hover:bg-slate-50"
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
              </button>
            ))}
          </div>

          {errorMsg && (
            <div
              role="alert"
              className="mt-4 p-3.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800 flex items-start gap-2 font-medium"
            >
              <AlertCircle className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />
              <span>{errorMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {roleTab === ROLES.RESTAURANT ? (
              <>
                <div className="grid sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1.5">
                      Owner Name
                    </label>
                    <input
                      type="text"
                      required
                      value={form.owner_name}
                      onChange={(e) => updateField("owner_name", e.target.value)}
                      placeholder="Owner full name"
                      className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                    />
                    {renderFieldError("owner_name")}
                  </div>

                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1.5">
                      Restaurant Name
                    </label>
                    <input
                      type="text"
                      required
                      value={form.restaurant_name}
                      onChange={(e) =>
                        updateField("restaurant_name", e.target.value)
                      }
                      placeholder="Kitchen / Restaurant name"
                      className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                    />
                    {renderFieldError("restaurant_name")}
                  </div>
                </div>

                <div className="grid sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1.5">
                      Cuisine Type
                    </label>
                    <select
                      value={form.cuisine}
                      onChange={(e) => updateField("cuisine", e.target.value)}
                      className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                    >
                      {FOOD_CATEGORY_LIST.map((cat) => (
                        <option key={cat} value={cat}>
                          {cat}
                        </option>
                      ))}
                    </select>
                    {renderFieldError("cuisine")}
                  </div>

                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1.5">
                      Phone Number
                    </label>
                    <div className="relative">
                      <Phone className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                      <input
                        type="tel"
                        required
                        value={form.phone}
                        onChange={(e) => updateField("phone", e.target.value)}
                        placeholder="+91 98765 43210"
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                      />
                    </div>
                    {renderFieldError("phone")}
                  </div>
                </div>
              </>
            ) : (
              <div className="grid sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1.5">
                    Full Name
                  </label>
                  <div className="relative">
                    <User className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      required
                      value={form.name}
                      onChange={(e) => updateField("name", e.target.value)}
                      placeholder="Your full name"
                      className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                    />
                  </div>
                  {renderFieldError("name")}
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1.5">
                    Phone Number
                  </label>
                  <div className="relative">
                    <Phone className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="tel"
                      required
                      value={form.phone}
                      onChange={(e) => updateField("phone", e.target.value)}
                      placeholder="+91 98765 43210"
                      className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                    />
                  </div>
                  {renderFieldError("phone")}
                </div>
              </div>
            )}

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                Email Address
              </label>
              <div className="relative">
                <Mail className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  value={form.email}
                  onChange={(e) => updateField("email", e.target.value)}
                  placeholder="you@example.com"
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                />
              </div>
              {renderFieldError("email")}
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                {roleTab === ROLES.RESTAURANT
                  ? "Restaurant Address"
                  : roleTab === ROLES.DELIVERY_PARTNER
                  ? "Delivery Hub / Base Address"
                  : "Delivery Address"}
              </label>
              <div className="relative">
                <MapPin className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  required
                  value={
                    roleTab === ROLES.RESTAURANT
                      ? form.restaurant_address
                      : form.address
                  }
                  onChange={(e) =>
                    updateField(
                      roleTab === ROLES.RESTAURANT
                        ? "restaurant_address"
                        : "address",
                      e.target.value
                    )
                  }
                  placeholder="Street, area, city"
                  className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                />
              </div>
              {renderFieldError(
                roleTab === ROLES.RESTAURANT ? "restaurant_address" : "address"
              )}
            </div>

            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  Password
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={form.password}
                    onChange={(e) => updateField("password", e.target.value)}
                    placeholder="8+ chars, A-Z, a-z, 0-9"
                    className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  />
                </div>
                {renderFieldError("password")}
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  Confirm Password
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={form.confirm_password}
                    onChange={(e) =>
                      updateField("confirm_password", e.target.value)
                    }
                    placeholder="Re-enter password"
                    className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  />
                </div>
                {renderFieldError("confirm_password")}
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full inline-flex items-center justify-center gap-2 py-3 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition shadow-sm disabled:opacity-60"
            >
              {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
              {submitting
                ? "Creating account..."
                : `Register as ${ROLE_LABELS[roleTab]}`}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-600">
            Already registered?{" "}
            <Link to="/login" className="font-bold text-brand-600 hover:underline">
              Sign in here
            </Link>
          </p>
        </div>
      </div>
    </PublicLayout>
  );
}
