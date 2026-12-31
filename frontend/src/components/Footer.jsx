import { Link } from "react-router-dom";
import { Cloud, ShieldCheck, UtensilsCrossed } from "lucide-react";

export default function Footer() {
  return (
    <footer className="bg-navy-900 text-slate-300 mt-auto">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
          <div className="md:col-span-2">
            <div className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-xl bg-brand-500 text-white flex items-center justify-center">
                <UtensilsCrossed className="h-5 w-5" />
              </div>
              <span className="text-lg font-extrabold text-white">
                Crave<span className="text-brand-400">Cloud</span>
              </span>
            </div>
            <p className="mt-3 text-sm text-slate-400 max-w-md leading-relaxed">
              Next-Gen Online Food Delivery Platform connecting Customers,
              Restaurants, and Delivery Partners. Powered by Flask, React,
              Tailwind CSS, and AWS (EC2, DynamoDB, IAM, SNS).
            </p>
            <div className="mt-4 flex flex-wrap items-center gap-3 text-xs text-slate-400">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-navy-800 border border-slate-700">
                <Cloud className="h-3.5 w-3.5 text-brand-400" />
                AWS Cloud Architecture
              </span>
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-navy-800 border border-slate-700">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
                Verified JWT &amp; Escrow Payments
              </span>
            </div>
          </div>

          <div>
            <h4 className="text-sm font-bold text-white mb-3">Dashboards</h4>
            <ul className="space-y-2 text-sm">
              <li>
                <Link to="/customer/dashboard" className="hover:text-brand-400 transition">
                  Customer Portal
                </Link>
              </li>
              <li>
                <Link to="/restaurant/dashboard" className="hover:text-brand-400 transition">
                  Restaurant Dashboard
                </Link>
              </li>
              <li>
                <Link to="/delivery/dashboard" className="hover:text-brand-400 transition">
                  Delivery Partner Portal
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h4 className="text-sm font-bold text-white mb-3">Quick Links</h4>
            <ul className="space-y-2 text-sm">
              <li>
                <Link to="/customer/restaurants" className="hover:text-brand-400 transition">
                  Browse Restaurants
                </Link>
              </li>
              <li>
                <Link to="/customer/search" className="hover:text-brand-400 transition">
                  Search Food
                </Link>
              </li>
              <li>
                <Link to="/login" className="hover:text-brand-400 transition">
                  Sign In
                </Link>
              </li>
              <li>
                <Link to="/register" className="hover:text-brand-400 transition">
                  Create Account
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 pt-6 border-t border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500">
          <p>
            © 2026 CraveCloud Platform. All rights reserved. Online payments are
            routed via RBI-regulated payment gateway escrow.
          </p>
          <p>React + Tailwind CSS + Flask + AWS</p>
        </div>
      </div>
    </footer>
  );
}
