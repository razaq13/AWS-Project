from flask import Blueprint, request
from flask_jwt_extended import jwt_required
from app.middleware.auth_middleware import get_authenticated_user, role_required
from app.services.order_service import OrderService
from app.utils.constants import ROLE_CUSTOMER
from app.utils.responses import success_response
from app.utils.validators import (
    OrderCreateSchema,
    OrderStatusUpdateSchema,
    validate_payload,
)

order_bp = Blueprint("orders", __name__, url_prefix="/api/orders")


def _parse_limit(raw_val, default=20):
    try:
        return int(raw_val if raw_val is not None else default)
    except (TypeError, ValueError):
        return default


@order_bp.post("")
@role_required(ROLE_CUSTOMER)
def create_order():
    current_user = get_authenticated_user()
    validated = validate_payload(OrderCreateSchema, request.get_json(silent=True) or {})
    idempotency_key = request.headers.get("Idempotency-Key", "")
    result = OrderService.create_order(
        current_user["user_id"],
        validated,
        header_idempotency_key=idempotency_key,
    )
    return success_response(
        data={
            "order": result["order"],
            "idempotent_replay": result["idempotent_replay"],
        },
        message=(
            "Order already placed (idempotent replay)"
            if result["idempotent_replay"]
            else "Order placed successfully"
        ),
        status_code=200 if result["idempotent_replay"] else 201,
    )


@order_bp.get("/my-orders")
@role_required(ROLE_CUSTOMER)
def list_my_orders():
    current_user = get_authenticated_user()
    status = request.args.get("status")
    limit = _parse_limit(request.args.get("limit"), 20)
    cursor = request.args.get("cursor")
    page = OrderService.list_customer_orders(
        customer_id=current_user["user_id"],
        status=status,
        limit=limit,
        cursor=cursor,
    )
    orders = page["items"]
    return success_response(
        data={
            "orders": orders,
            "count": len(orders),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Customer orders retrieved successfully",
    )


@order_bp.get("")
@jwt_required()
def list_orders():
    current_user = get_authenticated_user()
    status = request.args.get("status")
    limit = _parse_limit(request.args.get("limit"), 20)
    cursor = request.args.get("cursor")
    page = OrderService.list_orders_for_user(
        current_user=current_user, status=status, limit=limit, cursor=cursor
    )
    orders = page["items"]
    return success_response(
        data={
            "orders": orders,
            "count": len(orders),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Orders retrieved successfully",
    )


@order_bp.get("/<order_id>")
@jwt_required()
def get_order(order_id):
    current_user = get_authenticated_user()
    order = OrderService.get_order_for_user(order_id, current_user)
    return success_response(
        data={"order": order},
        message="Order retrieved successfully",
    )


@order_bp.put("/<order_id>/status")
@jwt_required()
def update_order_status(order_id):
    current_user = get_authenticated_user()
    validated = validate_payload(OrderStatusUpdateSchema, request.get_json(silent=True))
    updated = OrderService.update_order_status(
        order_id=order_id,
        current_user=current_user,
        next_status=validated["status"],
        reason=validated.get("reason", ""),
    )
    return success_response(
        data={"order": updated},
        message="Order status updated successfully",
    )
