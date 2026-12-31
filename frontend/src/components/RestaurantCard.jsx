import { Clock, MapPin, Star } from "lucide-react";
import { Link } from "react-router-dom";
import StatusBadge from "./StatusBadge";
import {
  formatCurrency,
  getFallbackImage,
  handleImageError,
} from "../utils/formatters";

export default function RestaurantCard({ restaurant, to }) {
  const targetUrl = to || `/customer/restaurants/${restaurant.restaurant_id}`;

  return (
    <Link
      to={targetUrl}
      className="group bg-white border border-slate-200/80 rounded-2xl overflow-hidden shadow-card hover:shadow-soft hover:-translate-y-0.5 transition duration-200 flex flex-col"
    >
      <div className="relative h-48 overflow-hidden bg-slate-100">
        <img
          src={
            restaurant.image_url || getFallbackImage(restaurant.restaurant_name)
          }
          alt={restaurant.restaurant_name}
          onError={(e) => handleImageError(e, restaurant.restaurant_name)}
          className="h-full w-full object-cover group-hover:scale-105 transition duration-300"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-navy-900/60 via-transparent to-transparent" />
        <div className="absolute top-3 left-3">
          <StatusBadge status={restaurant.is_open ? "OPEN" : "CLOSED"} />
        </div>
        <div className="absolute bottom-3 left-3 right-3 flex items-center justify-between text-white">
          {restaurant.rating ? (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-navy-900/80 backdrop-blur-sm text-xs font-bold">
              <Star className="h-3.5 w-3.5 text-amber-400 fill-amber-400" />
              {restaurant.rating}
            </span>
          ) : (
            <span />
          )}
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-navy-900/80 backdrop-blur-sm text-xs font-semibold">
            <Clock className="h-3.5 w-3.5 text-brand-400" />
            {restaurant.delivery_time || "25-35 min"}
          </span>
        </div>
      </div>

      <div className="p-4 flex-1 flex flex-col">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-base font-bold text-navy-900 group-hover:text-brand-600 transition line-clamp-1">
            {restaurant.restaurant_name}
          </h3>
          <span className="text-xs font-semibold px-2 py-0.5 rounded-md bg-brand-50 text-brand-700 shrink-0">
            {restaurant.cuisine}
          </span>
        </div>

        <p className="text-xs text-slate-500 mt-1.5 line-clamp-2 leading-relaxed flex-1">
          {restaurant.description}
        </p>

        <div className="mt-3 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
          <span className="inline-flex items-center gap-1 truncate max-w-[65%]">
            <MapPin className="h-3.5 w-3.5 text-slate-400 shrink-0" />
            <span className="truncate">{restaurant.address}</span>
          </span>
          {restaurant.price_for_two ? (
            <span className="font-semibold text-navy-800 tabular-nums shrink-0">
              {formatCurrency(restaurant.price_for_two)} for two
            </span>
          ) : (
            <span className="font-semibold text-brand-600 shrink-0">
              View Menu →
            </span>
          )}
        </div>
      </div>
    </Link>
  );
}
