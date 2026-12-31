import { Link } from "react-router-dom";
import PublicLayout from "../../layouts/PublicLayout";
import { Compass } from "lucide-react";

export default function NotFoundPage() {
  return (
    <PublicLayout>
      <div className="max-w-lg mx-auto px-4 py-20 text-center">
        <div className="h-16 w-16 rounded-2xl bg-brand-50 text-brand-500 flex items-center justify-center mx-auto mb-5">
          <Compass className="h-8 w-8" />
        </div>
        <h1 className="text-3xl font-extrabold text-navy-900">Page Not Found</h1>
        <p className="text-sm text-slate-500 mt-2">
          The page you are looking for does not exist or has moved.
        </p>
        <Link
          to="/"
          className="inline-block mt-6 px-6 py-3 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition shadow-sm"
        >
          Back to Home
        </Link>
      </div>
    </PublicLayout>
  );
}
