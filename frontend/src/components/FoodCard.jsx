import { Minus, Plus, ShoppingBag, Star } from "lucide-react";
import {
  formatCurrency,
  getFallbackImage,
  handleImageError,
} from "../utils/formatters";
import StatusBadge from "./StatusBadge";

export default function FoodCard({
  item,
  restaurantName,
  quantityInCart = 0,
  onAdd,
  onIncrement,
  onDecrement,
  onViewDetails,
  isRestaurantOpen = true,
}) {
  const availStatus =
    item.availability_status ||
    (item.availability ? "AVAILABLE" : "UNAVAILABLE");
  const isAvailable = Boolean(item.availability) && availStatus === "AVAILABLE";
  const canOrder = isAvailable && isRestaurantOpen;

  return (
    <div className="bg-white border border-slate-200/80 rounded-2xl overflow-hidden shadow-card hover:shadow-soft transition flex flex-col">
      <div
        className={`relative h-44 bg-slate-100 overflow-hidden ${
          onViewDetails ? "cursor-pointer" : ""
        }`}
        onClick={onViewDetails}
      >
        <img
          src={item.image_url || getFallbackImage(item.food_name)}
          alt={item.food_name}
          onError={(e) => handleImageError(e, item.food_name)}
          className={`h-full w-full object-cover transition duration-300 ${
            !canOrder ? "grayscale opacity-75" : "hover:scale-105"
          }`}
        />
        {typeof item.is_veg === "boolean" && (
          <div className="absolute top-3 left-3 flex items-center gap-2">
            <span
              className={`px-2 py-0.5 rounded-md text-[11px] font-bold bg-white/95 shadow-sm border ${
                item.is_veg
                  ? "text-emerald-700 border-emerald-200"
                  : "text-red-700 border-red-200"
              }`}
            >
              {item.is_veg ? "● VEG" : "▲ NON-VEG"}
            </span>
          </div>
        )}
        <span className="absolute top-3 right-3 px-2.5 py-0.5 rounded-full bg-navy-900/80 text-white text-xs font-semibold">
          {item.category}
        </span>
      </div>

      <div className="p-4 flex-1 flex flex-col">
        <div className="flex items-start justify-between gap-2">
          <h3
            onClick={onViewDetails}
            className={`text-base font-bold text-navy-900 leading-snug ${
              onViewDetails ? "cursor-pointer hover:text-brand-600 transition" : ""
            }`}
          >
            {item.food_name}
          </h3>
          {item.rating && (
            <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-600 shrink-0">
              <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
              {item.rating}
            </span>
          )}
        </div>

        {restaurantName && (
          <p className="text-xs font-medium text-brand-600 mt-0.5">
            {restaurantName}
          </p>
        )}

        <p className="text-xs text-slate-500 mt-1.5 line-clamp-2 leading-relaxed flex-1">
          {item.description}
        </p>

        <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between gap-3">
          <div>
            <p className="text-base font-extrabold text-navy-900 tabular-nums">
              {formatCurrency(item.price)}
            </p>
            {!isAvailable && (
              <div className="mt-1">
                <StatusBadge status={availStatus} />
              </div>
            )}
          </div>

          {!canOrder ? (
            <span className="px-3 py-1.5 rounded-xl bg-slate-100 text-slate-500 text-xs font-semibold">
              {!isRestaurantOpen
                ? "Closed"
                : availStatus === "OUT_OF_STOCK"
                ? "Out of Stock"
                : "Unavailable"}
            </span>
          ) : quantityInCart > 0 ? (
            <div className="inline-flex items-center gap-2 bg-brand-50 border border-brand-200 rounded-xl px-2 py-1">
              <button
                type="button"
                onClick={onDecrement}
                className="h-7 w-7 rounded-lg bg-white text-brand-600 hover:bg-brand-100 flex items-center justify-center transition shadow-sm"
                aria-label="Decrease quantity"
              >
                <Minus className="h-3.5 w-3.5" />
              </button>
              <span className="w-5 text-center text-sm font-bold text-navy-900 tabular-nums">
                {quantityInCart}
              </span>
              <button
                type="button"
                onClick={onIncrement}
                className="h-7 w-7 rounded-lg bg-brand-500 text-white hover:bg-brand-600 flex items-center justify-center transition shadow-sm"
                aria-label="Increase quantity"
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={onAdd}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-bold transition shadow-sm"
            >
              <ShoppingBag className="h-3.5 w-3.5" />
              Add
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
