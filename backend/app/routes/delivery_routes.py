from flask import Blueprint, request
from app.middleware.auth_middleware import get_authenticated_user, role_required
from app.services.delivery_service import DeliveryService
from app.utils.constants import ROLE_DELIVERY_PARTNER
from app.utils.responses import success_response
from app.utils.validators import (
    DeliveryAssignSchema,
    DeliveryStatusUpdateSchema,
    validate_payload,
)

delivery_bp = Blueprint("deliveries", __name__, url_prefix="/api/deliveries")
partner_delivery_bp = Blueprint("partner_delivery", __name__, url_prefix="/api/delivery")


def _parse_limit(raw_val, default=20):
    try:
        return int(raw_val if raw_val is not None else default)
    except (TypeError, ValueError):
        return default


# --- Phase 4 / 6 /deliveries endpoints (preserved for backward compatibility) ---

@delivery_bp.get("")
@role_required(ROLE_DELIVERY_PARTNER)
def list_deliveries():
    current_user = get_authenticated_user()
    status = request.args.get("delivery_status")
    order_id = request.args.get("order_id")
    limit = _parse_limit(request.args.get("limit"), 20)
    cursor = request.args.get("cursor")
    page = DeliveryService.list_deliveries_for_partner(
        partner_id=current_user["user_id"],
        delivery_status=status,
        order_id=order_id,
        limit=limit,
        cursor=cursor,
    )
    deliveries = page["items"]
    return success_response(
        data={
            "deliveries": deliveries,
            "count": len(deliveries),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Deliveries retrieved successfully",
    )


@delivery_bp.post("/assign")
@role_required(ROLE_DELIVERY_PARTNER)
def assign_delivery():
    current_user = get_authenticated_user()
    validated = validate_payload(DeliveryAssignSchema, request.get_json(silent=True))
    created = DeliveryService.assign_delivery(current_user, validated)
    return success_response(
        data={"delivery": created},
        message="Delivery assigned successfully",
        status_code=201,
    )


@delivery_bp.put("/<delivery_id>/status")
@role_required(ROLE_DELIVERY_PARTNER)
def update_delivery_status(delivery_id):
    current_user = get_authenticated_user()
    validated = validate_payload(DeliveryStatusUpdateSchema, request.get_json(silent=True))
    updated = DeliveryService.update_delivery_status(
        delivery_or_order_id=delivery_id,
        partner_id=current_user["user_id"],
        next_status=validated["status"],
    )
    return success_response(
        data={"delivery": updated},
        message="Delivery status updated successfully",
    )


# --- Phase 9 Delivery Partner Portal endpoints (/api/delivery/*) ---

@partner_delivery_bp.get("/dashboard")
@role_required(ROLE_DELIVERY_PARTNER)
def get_delivery_dashboard():
    current_user = get_authenticated_user()
    dashboard = DeliveryService.get_dashboard(current_user)
    return success_response(
        data=dashboard,
        message="Delivery partner dashboard retrieved successfully",
    )


@partner_delivery_bp.get("/available")
@role_required(ROLE_DELIVERY_PARTNER)
def list_available_deliveries():
    limit = _parse_limit(request.args.get("limit"), 20)
    cursor = request.args.get("cursor")
    page = DeliveryService.list_available_deliveries(limit=limit, cursor=cursor)
    return success_response(
        data={
            "deliveries": page["items"],
            "count": len(page["items"]),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Available delivery assignments retrieved successfully",
    )


@partner_delivery_bp.post("/<order_id>/accept")
@role_required(ROLE_DELIVERY_PARTNER)
def accept_delivery_assignment(order_id):
    current_user = get_authenticated_user()
    created = DeliveryService.assign_delivery(current_user, {"order_id": order_id})
    return success_response(
        data={"delivery": created},
        message="Delivery assignment accepted",
        status_code=201,
    )


@partner_delivery_bp.get("/my-deliveries")
@role_required(ROLE_DELIVERY_PARTNER)
def list_my_deliveries():
    current_user = get_authenticated_user()
    status = request.args.get("status") or request.args.get("delivery_status")
    limit = _parse_limit(request.args.get("limit"), 20)
    cursor = request.args.get("cursor")
    page = DeliveryService.list_deliveries_for_partner(
        partner_id=current_user["user_id"],
        delivery_status=status,
        limit=limit,
        cursor=cursor,
        enrich=True,
    )
    return success_response(
        data={
            "deliveries": page["items"],
            "count": len(page["items"]),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Partner deliveries retrieved successfully",
    )


@partner_delivery_bp.get("/<order_id>")
@role_required(ROLE_DELIVERY_PARTNER)
def get_delivery_detail(order_id):
    current_user = get_authenticated_user()
    detail = DeliveryService.get_delivery_details(
        identifier=order_id, partner_id=current_user["user_id"]
    )
    return success_response(
        data={"delivery": detail},
        message="Delivery details retrieved successfully",
    )


@partner_delivery_bp.patch("/<order_id>/status")
@role_required(ROLE_DELIVERY_PARTNER)
def patch_delivery_status(order_id):
    current_user = get_authenticated_user()
    validated = validate_payload(DeliveryStatusUpdateSchema, request.get_json(silent=True))
    updated = DeliveryService.update_delivery_status(
        delivery_or_order_id=order_id,
        partner_id=current_user["user_id"],
        next_status=validated["status"],
    )
    return success_response(
        data={"delivery": updated},
        message="Delivery status updated successfully",
    )
