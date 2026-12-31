export function formatCurrency(amount) {
  const numeric = Number(amount || 0);
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(numeric);
}

export function formatDateTime(isoString) {
  if (!isoString) return "—";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function getFallbackImage(title = "CraveCloud") {
  const safe = String(title).replace(/[<>&"']/g, "").slice(0, 22);
  const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='640' height='400' viewBox='0 0 640 400'><defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop offset='0%' stop-color='#FFF7ED'/><stop offset='100%' stop-color='#FED7AA'/></linearGradient></defs><rect width='640' height='400' fill='url(#g)'/><circle cx='320' cy='175' r='54' fill='#F97316' fill-opacity='0.18'/><text x='320' y='185' text-anchor='middle' font-family='sans-serif' font-size='36' fill='#EA580C'>🍽</text><text x='320' y='258' text-anchor='middle' font-family='sans-serif' font-size='20' font-weight='700' fill='#0F172A'>${safe}</text></svg>`;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

export function handleImageError(event, title) {
  if (event.currentTarget.dataset.fallbackApplied) return;
  event.currentTarget.dataset.fallbackApplied = "true";
  event.currentTarget.src = getFallbackImage(title);
}
