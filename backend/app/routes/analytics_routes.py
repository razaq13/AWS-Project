from flask import Blueprint, Response, request
from app.middleware.auth_middleware import role_required
from app.services.analytics_service import (
    AnalyticsService,
    parse_date_range,
)
from app.utils.constants import ROLE_ADMIN
from app.utils.responses import success_response

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/admin/analytics")


def _extract_date_range():
    return parse_date_range(
        range_key=request.args.get("range", "30d"),
        start_date_str=request.args.get("start_date"),
        end_date_str=request.args.get("end_date"),
    )


def _parse_int(raw_val, default):
    try:
        return int(raw_val if raw_val is not None else default)
    except (TypeError, ValueError):
        return default


@analytics_bp.get("/overview")
@role_required(ROLE_ADMIN)
def analytics_overview():
    dr = _extract_date_range()
    data = AnalyticsService.get_overview(dr)
    return success_response(data=data, message="Analytics overview retrieved successfully")


@analytics_bp.get("/orders")
@role_required(ROLE_ADMIN)
def analytics_orders():
    dr = _extract_date_range()
    group_by = request.args.get("group_by", "day")
    data = AnalyticsService.get_order_analytics(dr, group_by=group_by)
    return success_response(data=data, message="Order analytics retrieved successfully")


@analytics_bp.get("/revenue")
@role_required(ROLE_ADMIN)
def analytics_revenue():
    dr = _extract_date_range()
    group_by = request.args.get("group_by", "day")
    data = AnalyticsService.get_revenue_analytics(dr, group_by=group_by)
    return success_response(data=data, message="Order value analytics retrieved successfully")


@analytics_bp.get("/restaurants")
@role_required(ROLE_ADMIN)
def analytics_restaurants():
    dr = _extract_date_range()
    page = _parse_int(request.args.get("page"), 1)
    limit = _parse_int(request.args.get("limit"), 20)
    data = AnalyticsService.get_restaurant_analytics(dr, page=page, limit=limit)
    return success_response(data=data, message="Restaurant analytics retrieved successfully")


@analytics_bp.get("/delivery")
@role_required(ROLE_ADMIN)
def analytics_delivery():
    dr = _extract_date_range()
    data = AnalyticsService.get_delivery_analytics(dr)
    return success_response(data=data, message="Delivery analytics retrieved successfully")


@analytics_bp.get("/customers")
@role_required(ROLE_ADMIN)
def analytics_customers():
    dr = _extract_date_range()
    data = AnalyticsService.get_customer_analytics(dr)
    return success_response(data=data, message="Customer analytics retrieved successfully")


@analytics_bp.get("/export")
@role_required(ROLE_ADMIN)
def analytics_export_csv():
    dr = _extract_date_range()
    report_type = request.args.get("type", "summary")
    group_by = request.args.get("group_by", "day")
    csv_body, filename = AnalyticsService.export_report_csv(
        report_type=report_type,
        date_range=dr,
        group_by=group_by,
    )
    return Response(
        csv_body,
        status=200,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
