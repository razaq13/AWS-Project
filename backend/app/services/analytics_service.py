import csv
import io
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from flask import current_app
from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.utils.constants import ROLE_CUSTOMER, ROLE_DELIVERY_PARTNER
from app.utils.exceptions import ValidationError
from app.utils.validators import ORDER_STATUSES

VALID_RANGES = ("today", "7d", "30d", "90d", "custom")
VALID_GROUP_BY = ("day", "week", "month")
CANCELLED_OR_REJECTED = {"CANCELLED", "REJECTED"}
PENDING_PIPELINE = {"PENDING", "PLACED", "ACCEPTED", "PREPARING", "READY_FOR_PICKUP"}
ACTIVE_DELIVERY_STATUSES = {"ASSIGNED", "PICKED_UP", "IN_TRANSIT", "OUT_FOR_DELIVERY"}
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

_ANALYTICS_CACHE = {}
_CACHE_TTL_SECONDS = 20


def invalidate_analytics_cache():
    _ANALYTICS_CACHE.clear()


def _parse_utc_iso(value):
    if not value:
        return None
    raw = str(value).strip()
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _parse_ymd(value, field_name):
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            "Validation failed",
            errors={field_name: ["Date must use YYYY-MM-DD format."]},
        ) from exc


def parse_date_range(range_key="30d", start_date_str=None, end_date_str=None, now_utc=None):
    """Validate and resolve analytics UTC date window."""
    key = (range_key or "30d").strip().lower()
    if start_date_str and end_date_str and not range_key:
        key = "custom"
    if key not in VALID_RANGES:
        raise ValidationError(
            "Validation failed",
            errors={"range": [f"Range must be one of {', '.join(VALID_RANGES)}."]},
        )

    today = (now_utc or datetime.now(timezone.utc)).date()

    if key == "today":
        start_d = today
        end_d = today
    elif key == "7d":
        start_d = today - timedelta(days=6)
        end_d = today
    elif key == "30d":
        start_d = today - timedelta(days=29)
        end_d = today
    elif key == "90d":
        start_d = today - timedelta(days=89)
        end_d = today
    else:
        if not start_date_str or not end_date_str:
            raise ValidationError(
                "Validation failed",
                errors={"date_range": ["start_date and end_date are required for custom range."]},
            )
        start_d = _parse_ymd(start_date_str, "start_date")
        end_d = _parse_ymd(end_date_str, "end_date")
        if start_d > end_d:
            raise ValidationError(
                "Validation failed",
                errors={"date_range": ["start_date cannot be after end_date."]},
            )
        if (end_d - start_d).days > 366:
            raise ValidationError(
                "Validation failed",
                errors={"date_range": ["Date range cannot exceed 366 days."]},
            )

    return {
        "range": key,
        "start_date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        "start_iso": f"{start_d.isoformat()}T00:00:00Z",
        "end_iso": f"{end_d.isoformat()}T23:59:59Z",
    }


def validate_group_by(group_by):
    val = (group_by or "day").strip().lower()
    if val not in VALID_GROUP_BY:
        raise ValidationError(
            "Validation failed",
            errors={"group_by": [f"group_by must be one of {', '.join(VALID_GROUP_BY)}."]},
        )
    return val


def _bucket_label(dt, group_by):
    if group_by == "month":
        return dt.strftime("%Y-%m")
    if group_by == "week":
        iso_year, iso_week, _ = dt.isocalendar()
        return f"{iso_year}-W{iso_week:02d}"
    return dt.strftime("%Y-%m-%d")


def sanitize_csv_cell(value):
    """Neutralize spreadsheet formula injection vectors (=, +, -, @, tab, CR)."""
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    if text.startswith(FORMULA_PREFIXES) or text.lstrip().startswith(FORMULA_PREFIXES):
        return "'" + text
    return text


class IdempotentOrderRollup:
    """In-memory idempotent accumulator preventing double-counting duplicate order events."""

    def __init__(self):
        self._processed_events = set()
        self.daily_buckets = defaultdict(
            lambda: {"total_orders": 0, "completed_orders": 0, "cancelled_orders": 0, "order_value": 0.0}
        )

    def apply_event(self, event_id, created_at, order_status, total_amount):
        if not event_id or event_id in self._processed_events:
            return False
        dt = _parse_utc_iso(created_at)
        if not dt:
            return False
        self._processed_events.add(event_id)
        day_key = dt.strftime("%Y-%m-%d")
        bucket = self.daily_buckets[day_key]
        bucket["total_orders"] += 1
        status = str(order_status or "").upper()
        if status == "DELIVERED":
            bucket["completed_orders"] += 1
        elif status in CANCELLED_OR_REJECTED:
            bucket["cancelled_orders"] += 1
        if status not in CANCELLED_OR_REJECTED:
            bucket["order_value"] = round(bucket["order_value"] + float(total_amount or 0), 2)
        return True


class AnalyticsService:
    """Admin business intelligence calculations backed by DynamoDB GSIs."""

    @staticmethod
    def _fetch_all_for_query(query_fn):
        items = []
        cursor = None
        for _ in range(25):
            page = query_fn(cursor)
            items.extend(page.get("items", []))
            if not page.get("has_more") or not page.get("next_cursor"):
                break
            cursor = page["next_cursor"]
        return items

    @staticmethod
    def _fetch_orders_in_range(date_range):
        orders = []
        seen = set()
        for status in ORDER_STATUSES:
            batch = AnalyticsService._fetch_all_for_query(
                lambda cur, st=status: OrderRepository.list_by_status(
                    st,
                    start_iso=date_range["start_iso"],
                    end_iso=date_range["end_iso"],
                    limit=100,
                    cursor=cur,
                )
            )
            for item in batch:
                oid = item["order_id"]
                if oid not in seen:
                    seen.add(oid)
                    orders.append(item)
        return orders

    @staticmethod
    def _fetch_all_restaurants():
        return AnalyticsService._fetch_all_for_query(
            lambda cur: RestaurantRepository.list_paginated(
                include_suspended=True, limit=100, cursor=cur
            )
        )

    @staticmethod
    def _fetch_users_by_role(role, date_range=None):
        return AnalyticsService._fetch_all_for_query(
            lambda cur: UserRepository.list_by_role(
                role,
                start_iso=date_range["start_iso"] if date_range else None,
                end_iso=date_range["end_iso"] if date_range else None,
                limit=100,
                cursor=cur,
            )
        )

    @staticmethod
    def _cached(cache_key, builder_fn):
        if current_app.config.get("TESTING"):
            return builder_fn()
        now = time.monotonic()
        cached = _ANALYTICS_CACHE.get(cache_key)
        if cached and (now - cached["ts"]) < _CACHE_TTL_SECONDS:
            return cached["data"]
        data = builder_fn()
        _ANALYTICS_CACHE[cache_key] = {"ts": now, "data": data}
        return data

    @staticmethod
    def get_overview(date_range, use_cache=True):
        key = ("overview", date_range["start_iso"], date_range["end_iso"])

        def _build():
            orders = AnalyticsService._fetch_orders_in_range(date_range)
            restaurants = AnalyticsService._fetch_all_restaurants()
            partners = AnalyticsService._fetch_users_by_role(ROLE_DELIVERY_PARTNER)

            total_orders = len(orders)
            completed_orders = sum(1 for o in orders if o.get("order_status") == "DELIVERED")
            cancelled_orders = sum(
                1 for o in orders if o.get("order_status") in CANCELLED_OR_REJECTED
            )
            pending_orders = sum(
                1 for o in orders if o.get("order_status") in PENDING_PIPELINE
            )

            qualifying = [
                o for o in orders if o.get("order_status") not in CANCELLED_OR_REJECTED
            ]
            total_order_value = round(
                sum(float(o.get("total_amount", 0) or 0) for o in qualifying), 2
            )
            delivered_order_value = round(
                sum(
                    float(o.get("total_amount", 0) or 0)
                    for o in orders
                    if o.get("order_status") == "DELIVERED"
                ),
                2,
            )
            average_order_value = (
                round(total_order_value / len(qualifying), 2) if qualifying else None
            )
            completion_rate = (
                round((completed_orders / total_orders) * 100, 2)
                if total_orders > 0
                else None
            )

            active_restaurants = sum(
                1
                for r in restaurants
                if r.get("account_status", "ACTIVE") == "ACTIVE" and r.get("is_open", False)
            )
            active_delivery_partners = sum(
                1 for p in partners if p.get("account_status", "ACTIVE") == "ACTIVE"
            )

            return {
                "date_range": {
                    "range": date_range["range"],
                    "start_date": date_range["start_date"],
                    "end_date": date_range["end_date"],
                },
                "total_orders": total_orders,
                "completed_orders": completed_orders,
                "pending_orders": pending_orders,
                "cancelled_orders": cancelled_orders,
                "qualifying_orders": len(qualifying),
                "total_order_value": total_order_value,
                "delivered_order_value": delivered_order_value,
                "average_order_value": average_order_value,
                "completion_rate": completion_rate,
                "active_restaurants": active_restaurants,
                "total_restaurants": len(restaurants),
                "active_delivery_partners": active_delivery_partners,
                "metric_disclaimer": "Order value reflects COD and verified online gateway captures; marketplace settlements route through the payment gateway nodal/escrow account.",
            }

        return AnalyticsService._cached(key, _build) if use_cache else _build()

    @staticmethod
    def get_order_analytics(date_range, group_by="day"):
        gb = validate_group_by(group_by)
        orders = AnalyticsService._fetch_orders_in_range(date_range)

        buckets = defaultdict(
            lambda: {
                "total_orders": 0,
                "completed_orders": 0,
                "pending_orders": 0,
                "cancelled_orders": 0,
            }
        )
        status_counts = defaultdict(int)

        for order in orders:
            status = order.get("order_status", "UNKNOWN")
            status_counts[status] += 1
            dt = _parse_utc_iso(order.get("created_at"))
            if not dt:
                continue
            period = _bucket_label(dt, gb)
            b = buckets[period]
            b["total_orders"] += 1
            if status == "DELIVERED":
                b["completed_orders"] += 1
            elif status in CANCELLED_OR_REJECTED:
                b["cancelled_orders"] += 1
            elif status in PENDING_PIPELINE:
                b["pending_orders"] += 1

        trends = [
            {"period": period, **buckets[period]} for period in sorted(buckets.keys())
        ]
        status_distribution = [
            {"status": st, "count": count}
            for st, count in sorted(status_counts.items())
        ]
        return {
            "date_range": {
                "range": date_range["range"],
                "start_date": date_range["start_date"],
                "end_date": date_range["end_date"],
            },
            "group_by": gb,
            "trends": trends,
            "status_distribution": status_distribution,
        }

    @staticmethod
    def _group_order_value(orders, gb):
        buckets = defaultdict(
            lambda: {"order_value": 0.0, "delivered_value": 0.0, "order_count": 0}
        )
        for order in orders:
            status = order.get("order_status")
            if status in CANCELLED_OR_REJECTED:
                continue
            dt = _parse_utc_iso(order.get("created_at"))
            if not dt:
                continue
            period = _bucket_label(dt, gb)
            amt = float(order.get("total_amount", 0) or 0)
            b = buckets[period]
            b["order_value"] = round(b["order_value"] + amt, 2)
            b["order_count"] += 1
            if status == "DELIVERED":
                b["delivered_value"] = round(b["delivered_value"] + amt, 2)

        return [
            {
                "period": p,
                "order_value": buckets[p]["order_value"],
                "delivered_value": buckets[p]["delivered_value"],
                "order_count": buckets[p]["order_count"],
                "average_order_value": (
                    round(buckets[p]["order_value"] / buckets[p]["order_count"], 2)
                    if buckets[p]["order_count"] > 0
                    else None
                ),
            }
            for p in sorted(buckets.keys())
        ]

    @staticmethod
    def get_revenue_analytics(date_range, group_by="day"):
        gb = validate_group_by(group_by)
        orders = AnalyticsService._fetch_orders_in_range(date_range)
        qualifying = [
            o for o in orders if o.get("order_status") not in CANCELLED_OR_REJECTED
        ]
        total_value = round(sum(float(o.get("total_amount", 0) or 0) for o in qualifying), 2)
        delivered_value = round(
            sum(
                float(o.get("total_amount", 0) or 0)
                for o in qualifying
                if o.get("order_status") == "DELIVERED"
            ),
            2,
        )
        aov = round(total_value / len(qualifying), 2) if qualifying else None

        daily = AnalyticsService._group_order_value(orders, "day")
        weekly = AnalyticsService._group_order_value(orders, "week")
        monthly = AnalyticsService._group_order_value(orders, "month")
        trends = {"day": daily, "week": weekly, "month": monthly}[gb]

        return {
            "date_range": {
                "range": date_range["range"],
                "start_date": date_range["start_date"],
                "end_date": date_range["end_date"],
            },
            "group_by": gb,
            "summary": {
                "metric_type": "GROSS_ORDER_VALUE",
                "total_order_value": total_value,
                "delivered_order_value": delivered_value,
                "average_order_value": aov,
                "qualifying_orders": len(qualifying),
                "metric_note": "Values represent calculated Gross Order Value (excluding CANCELLED/REJECTED); real payment gateway settlement is not enabled.",
            },
            "trends": trends,
            "daily": daily,
            "weekly": weekly,
            "monthly": monthly,
        }

    @staticmethod
    def get_restaurant_analytics(date_range, page=1, limit=20):
        orders = AnalyticsService._fetch_orders_in_range(date_range)
        restaurants = AnalyticsService._fetch_all_restaurants()
        rest_map = {r["restaurant_id"]: r for r in restaurants}

        grouped = defaultdict(
            lambda: {
                "total_orders": 0,
                "completed_orders": 0,
                "cancelled_orders": 0,
                "pending_orders": 0,
                "order_value": 0.0,
            }
        )
        for order in orders:
            rid = order.get("restaurant_id")
            if not rid:
                continue
            status = order.get("order_status")
            g = grouped[rid]
            g["total_orders"] += 1
            if status == "DELIVERED":
                g["completed_orders"] += 1
            elif status in CANCELLED_OR_REJECTED:
                g["cancelled_orders"] += 1
            elif status in PENDING_PIPELINE:
                g["pending_orders"] += 1
            if status not in CANCELLED_OR_REJECTED:
                g["order_value"] = round(
                    g["order_value"] + float(order.get("total_amount", 0) or 0), 2
                )

        rows = []
        for rid, rest in rest_map.items():
            metrics = grouped[rid]
            total = metrics["total_orders"]
            comp_rate = (
                round((metrics["completed_orders"] / total) * 100, 2)
                if total > 0
                else None
            )
            rows.append(
                {
                    "restaurant_id": rid,
                    "restaurant_name": rest.get("restaurant_name", rid),
                    "cuisine": rest.get("cuisine", ""),
                    "account_status": rest.get("account_status", "ACTIVE"),
                    "total_orders": total,
                    "completed_orders": metrics["completed_orders"],
                    "cancelled_orders": metrics["cancelled_orders"],
                    "pending_orders": metrics["pending_orders"],
                    "order_value": metrics["order_value"],
                    "completion_rate": comp_rate,
                }
            )

        rows.sort(key=lambda r: (-r["total_orders"], -r["order_value"], r["restaurant_name"]))
        safe_page = max(1, int(page))
        safe_limit = max(1, min(int(limit), 100))
        start_idx = (safe_page - 1) * safe_limit
        sliced = rows[start_idx : start_idx + safe_limit]

        return {
            "date_range": {
                "range": date_range["range"],
                "start_date": date_range["start_date"],
                "end_date": date_range["end_date"],
            },
            "restaurants": sliced,
            "count": len(sliced),
            "total": len(rows),
            "page": safe_page,
            "has_more": (start_idx + safe_limit) < len(rows),
        }

    @staticmethod
    def get_delivery_analytics(date_range):
        partners = AnalyticsService._fetch_users_by_role(ROLE_DELIVERY_PARTNER)
        status_counts = defaultdict(int)
        all_durations = []
        partner_rows = []

        total_completed = 0
        total_active = 0

        for partner in partners:
            pid = partner["user_id"]
            deliveries = AnalyticsService._fetch_all_for_query(
                lambda cur, partner_id=pid: DeliveryRepository.list_by_partner(
                    partner_id=partner_id,
                    start_iso=date_range["start_iso"],
                    end_iso=date_range["end_iso"],
                    limit=100,
                    cursor=cur,
                )
            )
            p_completed = 0
            p_active = 0
            p_durations = []

            for del_rec in deliveries:
                d_status = del_rec.get("delivery_status", "ASSIGNED")
                status_counts[d_status] += 1
                if d_status == "DELIVERED":
                    p_completed += 1
                    total_completed += 1
                elif d_status in ACTIVE_DELIVERY_STATUSES:
                    p_active += 1
                    total_active += 1

                picked_dt = _parse_utc_iso(del_rec.get("picked_up_at"))
                delivered_dt = _parse_utc_iso(del_rec.get("delivered_at"))
                if picked_dt and delivered_dt and delivered_dt >= picked_dt:
                    mins = (delivered_dt - picked_dt).total_seconds() / 60.0
                    p_durations.append(mins)
                    all_durations.append(mins)

            partner_rows.append(
                {
                    "partner_id": pid,
                    "partner_name": partner.get("name", pid),
                    "account_status": partner.get("account_status", "ACTIVE"),
                    "active_deliveries": p_active,
                    "completed_deliveries": p_completed,
                    "total_deliveries": len(deliveries),
                    "average_duration_minutes": (
                        round(sum(p_durations) / len(p_durations), 2)
                        if p_durations
                        else None
                    ),
                }
            )

        partner_rows.sort(key=lambda r: (-r["completed_deliveries"], -r["total_deliveries"]))
        avg_duration = (
            round(sum(all_durations) / len(all_durations), 2)
            if all_durations
            else None
        )

        return {
            "date_range": {
                "range": date_range["range"],
                "start_date": date_range["start_date"],
                "end_date": date_range["end_date"],
            },
            "total_completed_deliveries": total_completed,
            "active_deliveries": total_active,
            "average_delivery_duration_minutes": avg_duration,
            "duration_sample_size": len(all_durations),
            "status_distribution": [
                {"status": st, "count": cnt} for st, cnt in sorted(status_counts.items())
            ],
            "partner_performance": partner_rows,
        }

    @staticmethod
    def get_customer_analytics(date_range):
        all_customers = AnalyticsService._fetch_users_by_role(ROLE_CUSTOMER)
        reg_in_range = AnalyticsService._fetch_users_by_role(
            ROLE_CUSTOMER, date_range=date_range
        )
        orders = AnalyticsService._fetch_orders_in_range(date_range)

        reg_buckets = defaultdict(int)
        for cust in reg_in_range:
            dt = _parse_utc_iso(cust.get("created_at"))
            if dt:
                reg_buckets[dt.strftime("%Y-%m-%d")] += 1

        cust_orders = defaultdict(lambda: {"order_count": 0, "total_order_value": 0.0})
        qualifying_count = 0
        for order in orders:
            if order.get("order_status") in CANCELLED_OR_REJECTED:
                continue
            cid = order.get("customer_id")
            if not cid:
                continue
            qualifying_count += 1
            cust_orders[cid]["order_count"] += 1
            cust_orders[cid]["total_order_value"] = round(
                cust_orders[cid]["total_order_value"] + float(order.get("total_amount", 0) or 0),
                2,
            )

        ordering_customers = len(cust_orders)
        repeat_customers = sum(
            1 for entry in cust_orders.values() if entry["order_count"] >= 2
        )
        avg_orders_per_customer = (
            round(qualifying_count / ordering_customers, 2)
            if ordering_customers > 0
            else None
        )

        # Avoid exposing customer PII (no emails, phones, or street addresses)
        customer_activity = [
            {
                "customer_id": cid,
                "order_count": entry["order_count"],
                "total_order_value": entry["total_order_value"],
                "is_repeat": entry["order_count"] >= 2,
            }
            for cid, entry in cust_orders.items()
        ]
        customer_activity.sort(key=lambda r: (-r["order_count"], -r["total_order_value"]))

        return {
            "date_range": {
                "range": date_range["range"],
                "start_date": date_range["start_date"],
                "end_date": date_range["end_date"],
            },
            "total_registered_customers": len(all_customers),
            "new_registrations_in_range": len(reg_in_range),
            "ordering_customers": ordering_customers,
            "repeat_customers": repeat_customers,
            "average_orders_per_customer": avg_orders_per_customer,
            "registration_trends": [
                {"period": p, "count": reg_buckets[p]}
                for p in sorted(reg_buckets.keys())
            ],
            "customer_activity": customer_activity[:25],
        }

    @staticmethod
    def export_report_csv(report_type, date_range, group_by="day"):
        kind = (report_type or "summary").strip().lower()
        output = io.StringIO()
        writer = csv.writer(output)

        if kind == "orders":
            orders = AnalyticsService._fetch_orders_in_range(date_range)
            orders.sort(key=lambda o: o.get("created_at", ""), reverse=True)
            writer.writerow(
                [
                    "Order ID",
                    "Created At (UTC)",
                    "Restaurant ID",
                    "Status",
                    "Order Value",
                    "Payment Method",
                    "Delivery Partner ID",
                ]
            )
            for o in orders:
                writer.writerow(
                    [
                        sanitize_csv_cell(o.get("order_id")),
                        sanitize_csv_cell(o.get("created_at")),
                        sanitize_csv_cell(o.get("restaurant_id")),
                        sanitize_csv_cell(o.get("order_status")),
                        sanitize_csv_cell(o.get("total_amount", 0)),
                        sanitize_csv_cell(o.get("payment_method", "COD")),
                        sanitize_csv_cell(o.get("delivery_partner_id") or ""),
                    ]
                )
        elif kind == "restaurants":
            data = AnalyticsService.get_restaurant_analytics(date_range, page=1, limit=100)
            writer.writerow(
                [
                    "Restaurant ID",
                    "Restaurant Name",
                    "Cuisine",
                    "Account Status",
                    "Total Orders",
                    "Completed Orders",
                    "Cancelled Orders",
                    "Order Value",
                    "Completion Rate (%)",
                ]
            )
            for r in data["restaurants"]:
                writer.writerow(
                    [
                        sanitize_csv_cell(r["restaurant_id"]),
                        sanitize_csv_cell(r["restaurant_name"]),
                        sanitize_csv_cell(r["cuisine"]),
                        sanitize_csv_cell(r["account_status"]),
                        sanitize_csv_cell(r["total_orders"]),
                        sanitize_csv_cell(r["completed_orders"]),
                        sanitize_csv_cell(r["cancelled_orders"]),
                        sanitize_csv_cell(r["order_value"]),
                        sanitize_csv_cell(
                            r["completion_rate"] if r["completion_rate"] is not None else "N/A"
                        ),
                    ]
                )
        elif kind == "delivery":
            data = AnalyticsService.get_delivery_analytics(date_range)
            writer.writerow(
                [
                    "Partner ID",
                    "Partner Name",
                    "Account Status",
                    "Active Deliveries",
                    "Completed Deliveries",
                    "Total Deliveries",
                    "Avg Duration (Minutes)",
                ]
            )
            for p in data["partner_performance"]:
                writer.writerow(
                    [
                        sanitize_csv_cell(p["partner_id"]),
                        sanitize_csv_cell(p["partner_name"]),
                        sanitize_csv_cell(p["account_status"]),
                        sanitize_csv_cell(p["active_deliveries"]),
                        sanitize_csv_cell(p["completed_deliveries"]),
                        sanitize_csv_cell(p["total_deliveries"]),
                        sanitize_csv_cell(
                            p["average_duration_minutes"]
                            if p["average_duration_minutes"] is not None
                            else "Unavailable"
                        ),
                    ]
                )
        elif kind == "customers":
            data = AnalyticsService.get_customer_analytics(date_range)
            writer.writerow(
                ["Customer ID", "Order Count", "Total Order Value", "Repeat Customer"]
            )
            for c in data["customer_activity"]:
                writer.writerow(
                    [
                        sanitize_csv_cell(c["customer_id"]),
                        sanitize_csv_cell(c["order_count"]),
                        sanitize_csv_cell(c["total_order_value"]),
                        sanitize_csv_cell("YES" if c["is_repeat"] else "NO"),
                    ]
                )
        elif kind == "summary":
            ov = AnalyticsService.get_overview(date_range, use_cache=False)
            writer.writerow(["Metric", "Value", "Notes"])
            rows = [
                ("Date Range", f"{ov['start_date']} to {ov['end_date']}" if "start_date" in ov else f"{date_range['start_date']} to {date_range['end_date']}", "UTC boundaries"),
                ("Total Orders", ov["total_orders"], "All orders in selected window"),
                ("Completed Orders", ov["completed_orders"], "Status DELIVERED"),
                ("Pending / Active Orders", ov["pending_orders"], "PENDING through READY_FOR_PICKUP"),
                ("Cancelled / Rejected Orders", ov["cancelled_orders"], "Excluded from order value"),
                ("Total Order Value", ov["total_order_value"], ov["metric_disclaimer"]),
                ("Delivered Order Value", ov["delivered_order_value"], "Completed orders only"),
                ("Average Order Value", ov["average_order_value"] if ov["average_order_value"] is not None else "Unavailable", "Qualifying order value / qualifying orders"),
                ("Order Completion Rate (%)", ov["completion_rate"] if ov["completion_rate"] is not None else "Unavailable", "Completed / Total * 100"),
                ("Active Restaurants", ov["active_restaurants"], "Open & ACTIVE kitchens"),
                ("Active Delivery Partners", ov["active_delivery_partners"], "ACTIVE courier accounts"),
            ]
            for label, val, note in rows:
                writer.writerow(
                    [sanitize_csv_cell(label), sanitize_csv_cell(val), sanitize_csv_cell(note)]
                )
        else:
            raise ValidationError(
                "Validation failed",
                errors={"type": ["Report type must be one of orders, restaurants, delivery, customers, summary."]},
            )

        filename = f"cravecloud-{kind}-{date_range['start_date']}-to-{date_range['end_date']}.csv"
        return output.getvalue(), filename
