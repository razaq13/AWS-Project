from flask import Blueprint, request
from app.middleware.auth_middleware import get_authenticated_user, role_required
from app.services.admin_service import AdminService
from app.utils.constants import ROLE_ADMIN
from app.utils.responses import success_response
from app.utils.validators import AdminAccountStatusSchema, validate_payload

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _parse_limit(raw_val, default=30):
    try:
        return int(raw_val if raw_val is not None else default)
    except (TypeError, ValueError):
        return default


@admin_bp.get("/dashboard")
@role_required(ROLE_ADMIN)
def admin_dashboard():
    data = AdminService.get_dashboard()
    return success_response(
        data=data,
        message="Admin dashboard retrieved successfully",
    )


@admin_bp.get("/users")
@role_required(ROLE_ADMIN)
def admin_list_users():
    page = AdminService.list_users(
        role=request.args.get("role"),
        search=request.args.get("search"),
        status=request.args.get("status"),
        limit=_parse_limit(request.args.get("limit"), 30),
        cursor=request.args.get("cursor"),
    )
    return success_response(
        data={
            "users": page["items"],
            "count": len(page["items"]),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Platform users retrieved successfully",
    )


@admin_bp.get("/users/<user_id>")
@role_required(ROLE_ADMIN)
def admin_get_user(user_id):
    user = AdminService.get_user(user_id)
    return success_response(
        data={"user": user},
        message="User details retrieved successfully",
    )


@admin_bp.patch("/users/<user_id>/status")
@role_required(ROLE_ADMIN)
def admin_update_user_status(user_id):
    admin_user = get_authenticated_user()
    validated = validate_payload(AdminAccountStatusSchema, request.get_json(silent=True))
    updated = AdminService.update_user_status(
        admin_user=admin_user,
        target_user_id=user_id,
        new_status=validated["status"],
        reason=validated.get("reason", ""),
    )
    return success_response(
        data={"user": updated},
        message=f"User account status updated to {validated['status']}",
    )


@admin_bp.get("/restaurants")
@role_required(ROLE_ADMIN)
def admin_list_restaurants():
    page = AdminService.list_restaurants(
        search=request.args.get("search"),
        status=request.args.get("status"),
        limit=_parse_limit(request.args.get("limit"), 30),
        cursor=request.args.get("cursor"),
    )
    return success_response(
        data={
            "restaurants": page["items"],
            "count": len(page["items"]),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Platform restaurants retrieved successfully",
    )


@admin_bp.get("/restaurants/<restaurant_id>")
@role_required(ROLE_ADMIN)
def admin_get_restaurant(restaurant_id):
    rest = AdminService.get_restaurant(restaurant_id)
    return success_response(
        data={"restaurant": rest},
        message="Restaurant details retrieved successfully",
    )


@admin_bp.patch("/restaurants/<restaurant_id>/status")
@role_required(ROLE_ADMIN)
def admin_update_restaurant_status(restaurant_id):
    admin_user = get_authenticated_user()
    validated = validate_payload(AdminAccountStatusSchema, request.get_json(silent=True))
    updated = AdminService.update_restaurant_status(
        admin_user=admin_user,
        restaurant_id=restaurant_id,
        new_status=validated["status"],
        reason=validated.get("reason", ""),
    )
    return success_response(
        data={"restaurant": updated},
        message=f"Restaurant status updated to {validated['status']}",
    )


@admin_bp.get("/delivery-partners")
@role_required(ROLE_ADMIN)
def admin_list_partners():
    page = AdminService.list_delivery_partners(
        search=request.args.get("search"),
        status=request.args.get("status"),
        limit=_parse_limit(request.args.get("limit"), 30),
        cursor=request.args.get("cursor"),
    )
    return success_response(
        data={
            "delivery_partners": page["items"],
            "count": len(page["items"]),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Delivery partners retrieved successfully",
    )


@admin_bp.get("/delivery-partners/<partner_id>")
@role_required(ROLE_ADMIN)
def admin_get_partner(partner_id):
    data = AdminService.get_delivery_partner(partner_id)
    return success_response(
        data=data,
        message="Delivery partner details retrieved successfully",
    )


@admin_bp.patch("/delivery-partners/<partner_id>/status")
@role_required(ROLE_ADMIN)
def admin_update_partner_status(partner_id):
    admin_user = get_authenticated_user()
    validated = validate_payload(AdminAccountStatusSchema, request.get_json(silent=True))
    updated = AdminService.update_delivery_partner_status(
        admin_user=admin_user,
        partner_id=partner_id,
        new_status=validated["status"],
        reason=validated.get("reason", ""),
    )
    return success_response(
        data={"delivery_partner": updated},
        message=f"Delivery partner status updated to {validated['status']}",
    )


@admin_bp.get("/orders")
@role_required(ROLE_ADMIN)
def admin_list_orders():
    page = AdminService.list_orders(
        status=request.args.get("status"),
        restaurant_id=request.args.get("restaurant_id"),
        customer_id=request.args.get("customer_id"),
        search=request.args.get("search"),
        limit=_parse_limit(request.args.get("limit"), 30),
        cursor=request.args.get("cursor"),
    )
    return success_response(
        data={
            "orders": page["items"],
            "count": len(page["items"]),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Platform orders retrieved successfully",
    )


@admin_bp.get("/orders/<order_id>")
@role_required(ROLE_ADMIN)
def admin_get_order(order_id):
    order = AdminService.get_order(order_id)
    return success_response(
        data={"order": order},
        message="Order details retrieved successfully",
    )


@admin_bp.get("/audit-logs")
@role_required(ROLE_ADMIN)
def admin_audit_logs():
    page = AdminService.list_audit_logs(
        admin_id=request.args.get("admin_id"),
        action=request.args.get("action"),
        search=request.args.get("search"),
        limit=_parse_limit(request.args.get("limit"), 30),
        cursor=request.args.get("cursor"),
    )
    return success_response(
        data={
            "audit_logs": page["items"],
            "count": len(page["items"]),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Audit logs retrieved successfully",
    )


@admin_bp.get("/settings")
@role_required(ROLE_ADMIN)
def admin_platform_settings():
    settings = AdminService.get_platform_settings()
    return success_response(
        data={"settings": settings},
        message="Platform settings retrieved successfully",
    )
