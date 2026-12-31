import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  Bike,
  Loader2,
  Lock,
  Mail,
  ShieldCheck,
  Store,
  User,
} from "lucide-react";
import PublicLayout from "../../layouts/PublicLayout";
import { ROLE_HOME_ROUTES } from "../../utils/constants";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../hooks/useToast";

const PLATFORM_PORTALS = [
  {
    icon: User,
    title: "Customer Ordering",
    desc: "Browse kitchens, place orders, pay via UPI/Card/COD, and track live delivery.",
  },
  {
    icon: Store,
    title: "Restaurant Partners",
    desc: "Manage menus, availability, order queues, and marketplace payouts.",
  },
  {
    icon: Bike,
    title: "Delivery Fleet",
    desc: "Claim ready orders and update pickup, transit, and drop-off statuses.",
  },
  {
    icon: ShieldCheck,
    title: "Platform Governance",
    desc: "Admin access to users, orders, payment settlements, and audit logs.",
  },
];

export default function LoginPage() {
  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setSubmitting(true);
    try {
      const user = await login(email.trim(), password);
      showToast(`Welcome back, ${user.name}!`, "success");
      const redirectTo = ROLE_HOME_ROUTES[user.role] || "/";
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setErrorMsg(err.message || "Invalid email or password.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <PublicLayout>
      <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="bg-white border border-slate-200/80 rounded-3xl shadow-soft overflow-hidden grid md:grid-cols-12">
          <div className="md:col-span-5 bg-navy-900 text-white p-8 flex flex-col justify-between">
            <div>
              <span className="inline-block px-3 py-1 rounded-full bg-brand-500/20 text-brand-300 text-xs font-bold mb-4">
                Secure Role-Based Access
              </span>
              <h1 className="text-2xl font-extrabold leading-snug">
                Sign in to CraveCloud
              </h1>
              <p className="text-sm text-slate-300 mt-2 leading-relaxed">
                Authenticate with your registered email and password. Access to
                Customer, Restaurant, Delivery Partner, and Administrator
                portals is enforced server-side.
              </p>
            </div>

            <div className="mt-8 space-y-3">
              {PLATFORM_PORTALS.map(({ icon: Icon, title, desc }) => (
                <div
                  key={title}
                  className="flex items-start gap-3 p-3 rounded-xl bg-white/5 border border-white/10"
                >
                  <Icon className="h-4 w-4 text-brand-400 shrink-0 mt-0.5" />
                  <div>
                    <p className="text-xs font-bold text-white">{title}</p>
                    <p className="text-[11px] text-slate-300 mt-0.5 leading-snug">
                      {desc}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="md:col-span-7 p-8 sm:p-10">
            <h2 className="text-2xl font-extrabold text-navy-900">Sign In</h2>
            <p className="text-sm text-slate-500 mt-1">
              Enter your email and password to access your account.
            </p>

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
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  Password
                </label>
                <div className="relative">
                  <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full inline-flex items-center justify-center gap-2 py-3 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition shadow-sm disabled:opacity-60"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                {submitting ? "Signing in..." : "Sign In"}
              </button>
            </form>

            <p className="mt-6 text-center text-sm text-slate-600">
              Don&apos;t have an account?{" "}
              <Link
                to="/register"
                className="font-bold text-brand-600 hover:underline"
              >
                Create one now
              </Link>
            </p>
          </div>
        </div>
      </div>
    </PublicLayout>
  );
}
