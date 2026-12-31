export default function StatCard({
  title,
  value,
  subtitle,
  icon: Icon,
  accent = "orange",
}) {
  const accentStyles = {
    orange: "bg-brand-50 text-brand-600",
    navy: "bg-slate-100 text-navy-900",
    green: "bg-emerald-50 text-emerald-600",
    amber: "bg-amber-50 text-amber-600",
    blue: "bg-sky-50 text-sky-600",
  };

  return (
    <div className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card hover:shadow-soft transition">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            {title}
          </p>
          <p className="text-2xl font-extrabold text-navy-900 mt-1.5 tabular-nums">
            {value}
          </p>
          {subtitle && (
            <p className="text-xs text-slate-500 mt-1">{subtitle}</p>
          )}
        </div>
        {Icon && (
          <div
            className={`h-11 w-11 rounded-xl flex items-center justify-center shrink-0 ${
              accentStyles[accent] || accentStyles.orange
            }`}
          >
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
    </div>
  );
}
