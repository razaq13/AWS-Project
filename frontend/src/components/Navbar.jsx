import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  LogOut,
  Menu,
  ShoppingBag,
  UtensilsCrossed,
  X,
} from "lucide-react";
import { ROLES, ROLE_HOME_ROUTES, ROLE_LABELS } from "../utils/constants";
import { useAuth } from "../hooks/useAuth";
import { useCart } from "../hooks/useCart";
import { useToast } from "../hooks/useToast";
import NotificationBell from "./NotificationBell";

export default function Navbar({ onToggleSidebar, showSidebarButton = false }) {
  const { user, isAuthenticated, logout } = useAuth();
  const { totals } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const dashboardRoute =
    isAuthenticated && user?.role
      ? ROLE_HOME_ROUTES[user.role]
      : "/customer/dashboard";

  const handleLogout = async () => {
    await logout();
    setMobileOpen(false);
    showToast("Signed out safely", "info");
    navigate("/login");
  };

  return (
    <header className="sticky top-0 z-40 bg-white/95 backdrop-blur-md border-b border-slate-200/80">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          {showSidebarButton && (
            <button
              type="button"
              onClick={onToggleSidebar}
              className="lg:hidden p-2 rounded-xl border border-slate-200 text-navy-800 hover:bg-slate-50"
              aria-label="Toggle dashboard menu"
            >
              <Menu className="h-5 w-5" />
            </button>
          )}
          <Link to="/" className="flex items-center gap-2.5 group">
            <div className="h-9 w-9 rounded-xl bg-brand-500 text-white flex items-center justify-center shadow-sm group-hover:bg-brand-600 transition">
              <UtensilsCrossed className="h-5 w-5" />
            </div>
            <div className="leading-tight">
              <span className="text-lg font-extrabold tracking-tight text-navy-900">
                Crave<span className="text-brand-500">Cloud</span>
              </span>
              <span className="hidden sm:block text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                Food Delivery Platform
              </span>
            </div>
          </Link>
        </div>

        <nav className="hidden md:flex items-center gap-6 text-sm font-semibold text-slate-600">
          <NavLink
            to="/"
            className={({ isActive }) =>
              `hover:text-brand-600 transition ${isActive ? "text-brand-600" : ""}`
            }
          >
            Home
          </NavLink>
          <NavLink
            to="/customer/restaurants"
            className={({ isActive }) =>
              `hover:text-brand-600 transition ${isActive ? "text-brand-600" : ""}`
            }
          >
            Restaurants
          </NavLink>
          <NavLink
            to="/customer/search"
            className={({ isActive }) =>
              `hover:text-brand-600 transition ${isActive ? "text-brand-600" : ""}`
            }
          >
            Explore Food
          </NavLink>
          {isAuthenticated && (
            <NavLink
              to={dashboardRoute}
              className={({ isActive }) =>
                `hover:text-brand-600 transition ${isActive ? "text-brand-600" : ""}`
              }
            >
              Dashboard
            </NavLink>
          )}
        </nav>

        <div className="hidden md:flex items-center gap-3">
          {(!isAuthenticated || user?.role === ROLES.CUSTOMER) && (
            <Link
              to="/customer/cart"
              className="relative inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 hover:border-brand-300 text-navy-900 text-xs font-bold transition"
            >
              <ShoppingBag className="h-4 w-4 text-brand-500" />
              <span>Cart</span>
              {totals.itemCount > 0 && (
                <span className="px-1.5 py-0.5 rounded-full bg-brand-500 text-white text-[10px] font-extrabold tabular-nums">
                  {totals.itemCount}
                </span>
              )}
            </Link>
          )}

          {isAuthenticated ? (
            <div className="flex items-center gap-2.5">
              <NotificationBell />
              <div className="px-3 py-1.5 rounded-xl bg-brand-50 border border-brand-100 text-xs">
                <span className="font-bold text-navy-900">{user?.name}</span>{" "}
                <span className="text-brand-600 font-semibold">
                  ({ROLE_LABELS[user?.role] || user?.role})
                </span>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-navy-900 hover:bg-navy-800 text-white text-xs font-bold transition"
              >
                <LogOut className="h-3.5 w-3.5" />
                Logout
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <Link
                to="/register"
                className="px-3.5 py-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-navy-900 text-xs font-bold transition"
              >
                Register
              </Link>
              <Link
                to="/login"
                className="px-3.5 py-2 rounded-xl bg-navy-900 hover:bg-navy-800 text-white text-xs font-bold transition"
              >
                Sign In
              </Link>
            </div>
          )}
        </div>

        <div className="flex md:hidden items-center gap-2">
          {isAuthenticated && <NotificationBell />}
          {(!isAuthenticated || user?.role === ROLES.CUSTOMER) && (
            <Link
              to="/customer/cart"
              className="relative p-2 rounded-xl border border-slate-200 text-navy-900"
              aria-label="Shopping cart"
            >
              <ShoppingBag className="h-5 w-5 text-brand-500" />
              {totals.itemCount > 0 && (
                <span className="absolute -top-1.5 -right-1.5 h-5 min-w-[20px] px-1 rounded-full bg-brand-500 text-white text-[10px] font-extrabold flex items-center justify-center">
                  {totals.itemCount}
                </span>
              )}
            </Link>
          )}
          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="p-2 rounded-xl border border-slate-200 text-navy-900"
            aria-label="Toggle navigation menu"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="md:hidden border-t border-slate-200 bg-white px-4 py-4 space-y-3">
          <div className="flex flex-col gap-2 text-sm font-semibold text-slate-700">
            <Link to="/" onClick={() => setMobileOpen(false)} className="py-1.5">
              Home
            </Link>
            <Link
              to="/customer/restaurants"
              onClick={() => setMobileOpen(false)}
              className="py-1.5"
            >
              Restaurants
            </Link>
            <Link
              to="/customer/search"
              onClick={() => setMobileOpen(false)}
              className="py-1.5"
            >
              Explore Food
            </Link>
            {isAuthenticated ? (
              <>
                <Link
                  to={dashboardRoute}
                  onClick={() => setMobileOpen(false)}
                  className="py-1.5 text-brand-600"
                >
                  My Dashboard ({ROLE_LABELS[user?.role]})
                </Link>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="text-left py-1.5 text-red-600 font-bold"
                >
                  Logout
                </button>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  onClick={() => setMobileOpen(false)}
                  className="py-1.5 text-brand-600"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  onClick={() => setMobileOpen(false)}
                  className="py-1.5"
                >
                  Create Account
                </Link>
              </>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
