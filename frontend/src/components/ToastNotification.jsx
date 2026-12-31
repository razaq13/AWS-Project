import { AlertCircle, CheckCircle2, Info, X, AlertTriangle } from "lucide-react";
import { useToast } from "../hooks/useToast";

const TYPE_CONFIG = {
  success: {
    icon: CheckCircle2,
    classes: "bg-white border-emerald-200 text-emerald-900",
    iconColor: "text-emerald-600",
  },
  error: {
    icon: AlertCircle,
    classes: "bg-white border-red-200 text-red-900",
    iconColor: "text-red-600",
  },
  warning: {
    icon: AlertTriangle,
    classes: "bg-white border-amber-200 text-amber-900",
    iconColor: "text-amber-600",
  },
  info: {
    icon: Info,
    classes: "bg-white border-slate-200 text-navy-900",
    iconColor: "text-brand-500",
  },
};

export default function ToastNotification() {
  const { toasts, removeToast } = useToast();

  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2.5 max-w-sm w-full pointer-events-none px-4 sm:px-0">
      {toasts.map((toast) => {
        const cfg = TYPE_CONFIG[toast.type] || TYPE_CONFIG.info;
        const Icon = cfg.icon;
        return (
          <div
            key={toast.id}
            className={`pointer-events-auto flex items-start gap-3 p-4 rounded-2xl border shadow-lg transition-all ${cfg.classes}`}
            role="alert"
          >
            <Icon className={`h-5 w-5 shrink-0 mt-0.5 ${cfg.iconColor}`} />
            <div className="flex-1 min-w-0">
              {toast.title && (
                <p className="text-xs font-bold uppercase tracking-wide mb-0.5">
                  {toast.title}
                </p>
              )}
              <p className="text-sm font-medium leading-snug">{toast.message}</p>
            </div>
            <button
              type="button"
              onClick={() => removeToast(toast.id)}
              className="text-slate-400 hover:text-slate-600 p-0.5 rounded-lg"
              aria-label="Dismiss notification"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
