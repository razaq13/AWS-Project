import { NavLink, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Bike,
  ClipboardList,
  History,
  LayoutDashboard,
  LogOut,
  Search,
  Shield,
  ShoppingBag,
  Store,
  User,
  Users,
  Utensils,
  X,
} from "lucide-react";
import { ROLES, ROLE_LABELS } from "../utils/constants";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";

const NAV_BY_ROLE = {
  [ROLES.CUSTOMER]: [
    { to: "/customer/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { to: "/customer/restaurants", label: "Browse Restaurants", icon: Store },
    { to: "/customer/search", label: "Food Search", icon: Search },
    { to: "/customer/cart", label: "Cart & Checkout", icon: ShoppingBag },
    { to: "/customer/orders", label: "My Orders", icon: ClipboardList },
    { to: "/customer/profile", label: "Profile", icon: User },
  ],
  [ROLES.RESTAURANT]: [
    { to: "/restaurant/dashboard", label: "Overview", icon: LayoutDashboard },
    { to: "/restaurant/menu", label: "Menu Management", icon: Utensils },
    { to: "/restaurant/orders", label: "Orders", icon: ClipboardList },
    { to: "/restaurant/profile", label: "Profile & Settings", icon: Store },
  ],
  [ROLES.DELIVERY_PARTNER]: [
    { to: "/delivery/dashboard", label: "Overview", icon: LayoutDashboard },
    { to: "/delivery/assignments", label: "Assignments", icon: Bike },
    { to: "/delivery/history", label: "Delivery History", icon: History },
    { to: "/delivery/profile", label: "Partner Profile", icon: User },
  ],
  [ROLES.ADMIN]: [
    { to: "/admin/dashboard", label: "Overview", icon: LayoutDashboard },
    { to: "/admin/analytics", label: "Analytics & BI", icon: BarChart3 },
    { to: "/admin/users", label: "Users", icon: Users },
    { to: "/admin/restaurants", label: "Restaurants", icon: Store },
    { to: "/admin/delivery-partners", label: "Delivery Partners", icon: Bike },
    { to: "/admin/orders", label: "Orders", icon: ClipboardList },
    { to: "/admin/audit-logs", label: "Audit Logs", icon: Shield },
  ],
};

export default function Sidebar({ role, isOpenMobile, onCloseMobile }) {
  const { user, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const links = NAV_BY_ROLE[role] || NAV_BY_ROLE[ROLES.CUSTOMER];

  const handleLogout = async () => {
    await logout();
    onCloseMobile?.();
    showToast("Signed out safely", "info");
    navigate("/login");
  };

  const sidebarContent = (
    <div className="h-full flex flex-col justify-between bg-white border-r border-slate-200/80 p-4">
      <div>
        <div className="flex items-center justify-between lg:hidden mb-4 pb-3 border-b border-slate-100">
          <span className="text-sm font-extrabold text-navy-900">
            {ROLE_LABELS[role]} Menu
          </span>
          <button
            type="button"
            onClick={onCloseMobile}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-3.5 rounded-2xl bg-brand-50/70 border border-brand-100 mb-5">
          <p className="text-[11px] font-bold uppercase tracking-wider text-brand-600">
            {ROLE_LABELS[role]} Account
          </p>
          <p className="text-sm font-bold text-navy-900 mt-0.5 truncate">
            {user?.name || "Authenticated User"}
          </p>
          <p className="text-xs text-slate-500 truncate">{user?.email}</p>
        </div>

        <nav className="space-y-1">
          {links.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={onCloseMobile}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-semibold transition ${
                  isActive
                    ? "bg-brand-500 text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-50 hover:text-navy-900"
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="pt-4 border-t border-slate-100">
        <button
          type="button"
          onClick={handleLogout}
          className="w-full flex items-center justify-center gap-2 px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs font-bold text-navy-900 hover:bg-slate-50 transition"
        >
          <LogOut className="h-4 w-4 text-red-500" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden lg:block w-64 shrink-0">{sidebarContent}</aside>

      {isOpenMobile && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-navy-900/50 backdrop-blur-sm"
            onClick={onCloseMobile}
          />
          <div className="relative w-72 max-w-[85vw] h-full z-10">
            {sidebarContent}
          </div>
        </div>
      )}
    </>
  );
}
