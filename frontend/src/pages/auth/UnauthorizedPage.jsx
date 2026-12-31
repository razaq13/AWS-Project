import { Link } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import PublicLayout from "../../layouts/PublicLayout";
import { ROLE_HOME_ROUTES, ROLE_LABELS } from "../../utils/constants";
import { useAuth } from "../../hooks/useAuth";

export default function UnauthorizedPage() {
  const { user, isAuthenticated } = useAuth();
  const homeRoute =
    isAuthenticated && user?.role ? ROLE_HOME_ROUTES[user.role] || "/" : "/login";

  return (
    <PublicLayout>
      <div className="max-w-lg mx-auto px-4 py-20 text-center">
        <div className="h-16 w-16 rounded-2xl bg-red-50 text-red-600 flex items-center justify-center mx-auto mb-5">
          <ShieldAlert className="h-8 w-8" />
        </div>
        <h1 className="text-3xl font-extrabold text-navy-900">
          403 — Access Restricted
        </h1>
        <p className="text-sm text-slate-600 mt-2 leading-relaxed">
          {isAuthenticated
            ? `Your account role (${ROLE_LABELS[user?.role] || user?.role}) does not have permission to view this page.`
            : "Please sign in with an authorized account to access this section."}
        </p>
        <div className="mt-6 flex items-center justify-center gap-3">
          <Link
            to={homeRoute}
            className="px-5 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition shadow-sm"
          >
            {isAuthenticated ? "Go to My Dashboard" : "Sign In"}
          </Link>
          <Link
            to="/"
            className="px-5 py-2.5 rounded-xl border border-slate-200 text-navy-900 hover:bg-slate-50 text-sm font-bold transition"
          >
            Home
          </Link>
        </div>
      </div>
    </PublicLayout>
  );
}
