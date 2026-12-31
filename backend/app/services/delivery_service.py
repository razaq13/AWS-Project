import uuid
from datetime import datetime, timezone
from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.services.notification_service import NotificationService
from app.utils.constants import ROLE_DELIVERY_PARTNER
from app.utils.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)

ALLOWED_DELIVERY_TRANSITIONS = {
    "ASSIGNED": {"PICKED_UP"},
    "PICKED_UP": {"IN_TRANSIT", "OUT_FOR_DELIVERY"},
    "IN_TRANSIT": {"DELIVERED"},
    "OUT_FOR_DELIVERY": {"DELIVERED"},
    "DELIVERED": set(),
}


def _utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _mask_delivery_area(address):
    """Return coarse neighborhood/city area without exposing flat/house details pre-assignment."""
    parts = [p.strip() for p in str(address or "").split(",") if p.strip()]
    if len(parts) >= 3:
        return ", ".join(parts[-2:])
    if len(parts) == 2:
        return parts[-1]
    return "Local Delivery Zone"


def _build_items_summary(items):
    return ", ".join(
        f"{item.get('quantity', 1)}x {item.get('food_name', 'Item')}"
        for item in (items or [])
    )


class DeliveryService:
    """Business logic for delivery assignment, dashboard metrics, and partner status tracking."""

    @staticmethod
    def _enrich_available_order(order, rest_cache=None):
        rest_cache = rest_cache if rest_cache is not None else {}
        rest_id = order.get("restaurant_id")
        if rest_id and rest_id not in rest_cache:
            rest_cache[rest_id] = RestaurantRepository.get_by_id(rest_id)
        restaurant = rest_cache.get(rest_id) if rest_id else None
        items = order.get("items") or []
        return {
            "order_id": order["order_id"],
            "restaurant_id": rest_id,
            "restaurant_name": order.get("restaurant_name")
            or (restaurant.get("restaurant_name", "") if restaurant else ""),
            "pickup_address": restaurant.get("address", "") if restaurant else "",
            "delivery_area": _mask_delivery_area(order.get("delivery_address", "")),
            "items_summary": _build_items_summary(items),
            "item_count": sum(int(i.get("quantity", 1)) for i in items),
            "total_amount": float(order.get("total_amount", 0)),
            "payment_method": order.get("payment_method", "COD"),
            "order_status": order.get("order_status"),
            "delivery_status": "AVAILABLE",
            "ready_at": order.get("updated_at") or order.get("created_at"),
            "allowed_next_statuses": ["ASSIGNED"],
        }

    @staticmethod
    def _enrich_delivery_for_partner(
        delivery, order_cache=None, rest_cache=None, user_cache=None
    ):
        order_cache = order_cache if order_cache is not None else {}
        rest_cache = rest_cache if rest_cache is not None else {}
        user_cache = user_cache if user_cache is not None else {}

        order_id = delivery["order_id"]
        if order_id not in order_cache:
            order_cache[order_id] = OrderRepository.get_by_id(order_id)
        order = order_cache.get(order_id) or {}

        rest_id = order.get("restaurant_id")
        if rest_id and rest_id not in rest_cache:
            rest_cache[rest_id] = RestaurantRepository.get_by_id(rest_id)
        restaurant = rest_cache.get(rest_id) if rest_id else None

        cust_id = order.get("customer_id")
        if cust_id and cust_id not in user_cache:
            user_cache[cust_id] = UserRepository.get_by_id(cust_id)
        customer = user_cache.get(cust_id) if cust_id else None

        items = order.get("items") or []
        status = delivery.get("delivery_status", "ASSIGNED")

        return {
            **delivery,
            "order_status": order.get("order_status", status),
            "restaurant_id": rest_id,
            "restaurant_name": order.get("restaurant_name")
            or (restaurant.get("restaurant_name", "") if restaurant else ""),
            "restaurant_address": (
                restaurant.get("address", "") if restaurant else delivery.get("pickup_address", "")
            ),
            "pickup_address": delivery.get("pickup_address")
            or (restaurant.get("address", "") if restaurant else ""),
            "delivery_address": delivery.get("delivery_address")
            or order.get("delivery_address", ""),
            "customer_name": order.get("customer_name")
            or (customer.get("name", "Customer") if customer else "Customer"),
            "customer_phone": order.get("customer_phone")
            or (customer.get("phone", "") if customer else ""),
            "items": items,
            "items_summary": _build_items_summary(items),
            "item_count": sum(int(i.get("quantity", 1)) for i in items),
            "subtotal": float(order.get("subtotal", 0)),
            "delivery_fee": float(order.get("delivery_fee", 0)),
            "total_amount": float(order.get("total_amount", 0)),
            "payment_method": order.get("payment_method", "COD"),
            "payment_status": order.get("payment_status", "PENDING"),
            "allowed_next_statuses": sorted(ALLOWED_DELIVERY_TRANSITIONS.get(status, set())),
        }

    @staticmethod
    def get_dashboard(current_user):
        partner_id = current_user["user_id"]
        partner = UserRepository.get_by_id(partner_id)
        if not partner:
            raise NotFoundError("Delivery partner profile not found.")

        ready_orders = OrderRepository.list_by_status("READY_FOR_PICKUP", limit=100)["items"]
        available_orders = [o for o in ready_orders if not o.get("delivery_partner_id")]

        partner_deliveries = DeliveryRepository.list_by_partner(partner_id, limit=100)["items"]
        active_deliveries = [
            d for d in partner_deliveries if d.get("delivery_status") != "DELIVERED"
        ]
        completed_deliveries = [
            d for d in partner_deliveries if d.get("delivery_status") == "DELIVERED"
        ]

        order_cache, rest_cache, user_cache = {}, {}, {}
        recent_activity = [
            DeliveryService._enrich_delivery_for_partner(
                d, order_cache=order_cache, rest_cache=rest_cache, user_cache=user_cache
            )
            for d in partner_deliveries[:5]
        ]

        return {
            "profile": UserRepository.sanitize(partner),
            "stats": {
                "available_count": len(available_orders),
                "active_count": len(active_deliveries),
                "completed_count": len(completed_deliveries),
                "total_deliveries": len(partner_deliveries),
            },
            "recent_activity": recent_activity,
        }

    @staticmethod
    def list_available_deliveries(limit=20, cursor=None):
        page = OrderRepository.list_by_status(
            "READY_FOR_PICKUP", limit=limit, cursor=cursor
        )
        rest_cache = {}
        available = [
            DeliveryService._enrich_available_order(order, rest_cache=rest_cache)
            for order in page["items"]
            if not order.get("delivery_partner_id")
        ]
        return {
            "items": available,
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        }

    @staticmethod
    def list_deliveries_for_partner(
        partner_id, delivery_status=None, order_id=None, limit=20, cursor=None, enrich=False
    ):
        page = DeliveryRepository.list_by_partner(
            partner_id=partner_id,
            delivery_status=delivery_status,
            order_id=order_id,
            limit=limit,
            cursor=cursor,
        )
        if enrich:
            order_cache, rest_cache, user_cache = {}, {}, {}
            page["items"] = [
                DeliveryService._enrich_delivery_for_partner(
                    d, order_cache=order_cache, rest_cache=rest_cache, user_cache=user_cache
                )
                for d in page["items"]
            ]
        return page

    @staticmethod
    def get_delivery_details(identifier, partner_id):
        delivery = DeliveryRepository.get_by_order_id(identifier)
        if not delivery and str(identifier).startswith("DEL-"):
            delivery = DeliveryRepository.get_by_id(identifier)

        if delivery:
            if delivery.get("delivery_partner_id") != partner_id:
                raise ForbiddenError(
                    "You do not have permission to view another partner's delivery."
                )
            return DeliveryService._enrich_delivery_for_partner(delivery)

        order = OrderRepository.get_by_id(identifier)
        if order:
            if order.get("delivery_partner_id") and order.get("delivery_partner_id") != partner_id:
                raise ForbiddenError(
                    "You do not have permission to view another partner's delivery."
                )
            if order.get("order_status") == "READY_FOR_PICKUP" and not order.get("delivery_partner_id"):
                return DeliveryService._enrich_available_order(order)

        raise NotFoundError(f"Delivery for '{identifier}' not found")

    @staticmethod
    def assign_delivery(current_user, validated_data):
        order_id = validated_data["order_id"]
        requested_partner = (validated_data.get("delivery_partner_id") or "").strip()
        partner_id = current_user["user_id"]

        if requested_partner and requested_partner != partner_id:
            raise ForbiddenError("You cannot assign deliveries to another partner.")

        order = OrderRepository.get_by_id(order_id)
        if not order:
            raise NotFoundError(f"Order '{order_id}' not found")
        if order.get("delivery_partner_id"):
            raise ConflictError(
                f"Order '{order_id}' has already been accepted by another delivery partner."
            )
        if order.get("order_status") != "READY_FOR_PICKUP":
            raise ConflictError(
                f"Order '{order_id}' must be READY_FOR_PICKUP before assignment (current: {order.get('order_status')})"
            )

        partner = UserRepository.get_by_id(partner_id)
        if not partner:
            raise NotFoundError(f"Delivery partner '{partner_id}' not found")
        if partner.get("role") != ROLE_DELIVERY_PARTNER:
            raise BadRequestError(f"User '{partner_id}' is not a delivery partner")

        if DeliveryRepository.get_by_order_id(order_id):
            raise ConflictError(
                f"Order '{order_id}' already has an active delivery assignment"
            )

        restaurant = RestaurantRepository.get_by_id(order.get("restaurant_id"))
        pickup_address = restaurant.get("address", "") if restaurant else ""

        now = _utc_now()
        delivery_id = f"DEL-{uuid.uuid4().hex[:6].upper()}"
        delivery_record = {
            "delivery_id": delivery_id,
            "order_id": order_id,
            "delivery_partner_id": partner_id,
            "pickup_status": "PENDING",
            "delivery_status": "ASSIGNED",
            "pickup_address": pickup_address,
            "delivery_address": order.get("delivery_address", ""),
            "assigned_at": now,
            "picked_up_at": None,
            "in_transit_at": None,
            "delivered_at": None,
            "status_history": [
                {
                    "status": "ASSIGNED",
                    "timestamp": now,
                    "updated_by": partner_id,
                }
            ],
        }
        created = DeliveryRepository.assign_delivery_and_update_order(
            delivery_record=delivery_record,
            order_id=order_id,
            partner_id=partner_id,
            now=now,
        )
        NotificationService.emit_delivery_assigned(order, created)
        return DeliveryService._enrich_delivery_for_partner(created)

    @staticmethod
    def update_delivery_status(delivery_or_order_id, partner_id, next_status):
        delivery = DeliveryRepository.get_by_id(delivery_or_order_id)
        if not delivery:
            delivery = DeliveryRepository.get_by_order_id(delivery_or_order_id)
        if not delivery:
            raise NotFoundError(f"Delivery '{delivery_or_order_id}' not found")

        if delivery.get("delivery_partner_id") != partner_id:
            raise ForbiddenError("You cannot update a delivery not assigned to you.")

        current_status = delivery["delivery_status"]
        allowed = ALLOWED_DELIVERY_TRANSITIONS.get(current_status, set())
        if next_status not in allowed:
            raise ConflictError(
                f"Cannot transition delivery from '{current_status}' to '{next_status}'",
                errors={"allowed_transitions": sorted(allowed)},
            )

        now = _utc_now()
        history = list(delivery.get("status_history") or [])
        history.append(
            {
                "status": next_status,
                "timestamp": now,
                "updated_by": partner_id,
            }
        )

        delivery_updates = {
            "delivery_status": next_status,
            "status_history": history,
        }
        order_updates = {
            "order_status": next_status,
            "delivery_status": next_status,
            "updated_at": now,
        }

        if next_status == "PICKED_UP":
            delivery_updates["pickup_status"] = "PICKED_UP"
            delivery_updates["picked_up_at"] = now
            order_updates["picked_up_at"] = now
        elif next_status in {"IN_TRANSIT", "OUT_FOR_DELIVERY"}:
            delivery_updates["in_transit_at"] = now
            order_updates["in_transit_at"] = now
        elif next_status == "DELIVERED":
            delivery_updates["delivered_at"] = now
            order_updates["delivered_at"] = now
            order = OrderRepository.get_by_id(delivery["order_id"])
            if order and order.get("payment_method") == "COD":
                order_updates["payment_status"] = "PAID"

        updated = DeliveryRepository.update_delivery_and_order_status(
            delivery_id=delivery["delivery_id"],
            partner_id=partner_id,
            expected_status=current_status,
            delivery_updates=delivery_updates,
            order_id=delivery["order_id"],
            order_updates=order_updates,
        )
        order_obj = OrderRepository.get_by_id(delivery["order_id"]) or {
            "order_id": delivery["order_id"],
            "customer_id": "",
            "restaurant_id": "",
        }
        if next_status == "PICKED_UP":
            NotificationService.emit_order_picked_up(order_obj, updated)
        elif next_status in {"IN_TRANSIT", "OUT_FOR_DELIVERY"}:
            NotificationService.emit_order_in_transit(order_obj, updated)
        elif next_status == "DELIVERED":
            NotificationService.emit_order_delivered(order_obj, updated)
        return DeliveryService._enrich_delivery_for_partner(updated)
