import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, History, RefreshCw } from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import StatusBadge from "../../components/StatusBadge";
import { ROLES } from "../../utils/constants";
import deliveryService from "../../services/deliveryService";
import { useToast } from "../../hooks/useToast";
import { formatCurrency, formatDateTime } from "../../utils/formatters";

export default function DeliveryHistory() {
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [deliveries, setDeliveries] = useState([]);
  const [nextCursor, setNextCursor] = useState(null);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await deliveryService.listMyDeliveries({
        status: "COMPLETED",
        limit: 20,
      });
      setDeliveries(res.data?.deliveries || []);
      setNextCursor(res.data?.next_cursor || null);
      setHasMore(Boolean(res.data?.has_more));
    } catch (err) {
      setError(err?.message || "Failed to load delivery history");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const handleLoadMore = async () => {
    if (!nextCursor || loadingMore) return;
    setLoadingMore(true);
    try {
      const res = await deliveryService.listMyDeliveries({
        status: "COMPLETED",
        limit: 20,
        cursor: nextCursor,
      });
      setDeliveries((prev) => [...prev, ...(res.data?.deliveries || [])]);
      setNextCursor(res.data?.next_cursor || null);
      setHasMore(Boolean(res.data?.has_more));
    } catch (err) {
      showToast(err?.message || "Could not load older deliveries", "error");
    } finally {
      setLoadingMore(false);
    }
  };

  return (
    <DashboardLayout role={ROLES.DELIVERY_PARTNER}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-navy-900">
              Delivery History
            </h1>
            <p className="text-sm text-slate-500">
              Completed drop-offs persisted in AWS DynamoDB.
            </p>
          </div>
          <button
            type="button"
            onClick={loadHistory}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-navy-800 transition"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>

        {loading ? (
          <LoadingSpinner label="Loading completed deliveries..." />
        ) : error ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">{error}</p>
            <button
              type="button"
              onClick={loadHistory}
              className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
            >
              Retry
            </button>
          </div>
        ) : deliveries.length === 0 ? (
          <EmptyState
            icon={History}
            title="No completed deliveries yet"
            description="Completed assignments will be recorded here automatically."
          />
        ) : (
          <div className="space-y-3">
            {deliveries.map((del) => (
              <div
                key={del.delivery_id || del.order_id}
                className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-card flex flex-wrap items-center justify-between gap-4"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-sm font-extrabold text-navy-900">
                      {del.order_id}
                    </h2>
                    <StatusBadge status={del.delivery_status} />
                  </div>
                  <p className="text-xs text-slate-600">
                    <span className="font-semibold text-navy-800">
                      {del.restaurant_name}
                    </span>{" "}
                    → {del.customer_name} • {del.delivery_address}
                  </p>
                  <p className="text-[11px] text-slate-400">
                    Delivered on {formatDateTime(del.delivered_at)}
                  </p>
                </div>

                <div className="flex items-center gap-3">
                  <span className="text-sm font-extrabold text-navy-900 tabular-nums">
                    {formatCurrency(del.total_amount)}
                  </span>
                  <button
                    type="button"
                    onClick={() => navigate(`/delivery/orders/${del.order_id}`)}
                    className="px-3.5 py-2 rounded-xl border border-slate-200 text-navy-800 hover:bg-slate-50 text-xs font-bold transition"
                  >
                    View Details
                  </button>
                </div>
              </div>
            ))}

            {hasMore && (
              <div className="text-center pt-2">
                <button
                  type="button"
                  disabled={loadingMore}
                  onClick={handleLoadMore}
                  className="px-5 py-2.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-navy-900 disabled:opacity-50"
                >
                  {loadingMore ? "Loading..." : "Load Older Deliveries"}
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
