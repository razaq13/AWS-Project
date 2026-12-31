import { useState } from "react";
import { ShieldCheck } from "lucide-react";
import Navbar from "../components/Navbar";
import Sidebar from "../components/Sidebar";
import { ROLE_LABELS } from "../utils/constants";

export default function DashboardLayout({ role, children }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="min-h-screen flex flex-col bg-cream">
      <Navbar
        showSidebarButton
        onToggleSidebar={() => setSidebarOpen((prev) => !prev)}
      />

      <div className="flex-1 flex max-w-7xl w-full mx-auto">
        <Sidebar
          role={role}
          isOpenMobile={sidebarOpen}
          onCloseMobile={() => setSidebarOpen(false)}
        />

        <main className="flex-1 min-w-0 p-4 sm:p-6 lg:p-8">
          <div className="mb-5 px-4 py-2.5 rounded-xl bg-emerald-50 border border-emerald-200/80 flex items-center gap-2 text-xs text-emerald-900">
            <ShieldCheck className="h-4 w-4 text-emerald-600 shrink-0" />
            <span>
              <strong>Authenticated Session ({ROLE_LABELS[role]}):</strong>{" "}
              Protected via Flask-JWT-Extended HttpOnly cookies &amp; CSRF,
              with AWS DynamoDB persistence for users, kitchens, menus, carts,
              and orders.
            </span>
          </div>
          {children}
        </main>
      </div>
    </div>
  );
}
