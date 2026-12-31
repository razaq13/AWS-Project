import uuid
from datetime import datetime, timezone
from flask import current_app
from app.repositories.cart_repository import CartRepository
from app.repositories.menu_repository import MenuRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.services.notification_service import NotificationService
from app.services.payment_service import calculate_settlement_split, mask_upi_vpa, validate_upi_vpa
from app.utils.constants import (
    ROLE_CUSTOMER,
    ROLE_DELIVERY_PARTNER,
    ROLE_RESTAURANT,
)
from app.utils.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)

ALLOWED_ORDER_TRANSITIONS = {
    "PENDING": {"ACCEPTED", "REJECTED", "CANCELLED"},
    "PLACED": {"ACCEPTED", "REJECTED", "CANCELLED"},
    "ACCEPTED": {"PREPARING", "CANCELLED"},
    "PREPARING": {"READY_FOR_PICKUP"},
    "READY_FOR_PICKUP": {"PICKED_UP"},
    "PICKED_UP": {"IN_TRANSIT", "OUT_FOR_DELIVERY"},
    "IN_TRANSIT": {"DELIVERED"},
    "OUT_FOR_DELIVERY": {"DELIVERED"},
    "REJECTED": set(),
    "CANCELLED": set(),
    "DELIVERED": set(),
}

RESTAURANT_ALLOWED_TARGET_STATUSES = {
    "ACCEPTED",
    "REJECTED",
    "PREPARING",
    "READY_FOR_PICKUP",
    "CANCELLED",
}


def _utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _mask_delivery_area(address):
    parts = [p.strip() for p in str(address or "").split(",") if p.strip()]
    if len(parts) >= 3:
        return ", ".join(parts[-2:])
    if len(parts) == 2:
        return parts[-1]
    return "Local Delivery Zone"


def _strip_customer_pii(order):
    """Remove customer contact PII before a delivery partner accepts the order."""
    sanitized = dict(order)
    sanitized.pop("customer_name", None)
    sanitized.pop("customer_phone", None)
    sanitized["delivery_address"] = _mask_delivery_area(order.get("delivery_address", ""))
    return sanitized


class OrderService:
    """Business logic for order creation, authorization, and controlled lifecycle."""

    @staticmethod
    def create_order(customer_id, validated_data, header_idempotency_key=""):
        idempotency_key = (
            validated_data.get("idempotency_key") or header_idempotency_key or ""
        ).strip()

        if idempotency_key:
            existing_order_id = OrderRepository.get_idempotency_order_id(
                customer_id, idempotency_key
            )
            if existing_order_id:
                existing_order = OrderRepository.get_by_id(existing_order_id)
                if existing_order:
                    return {"order": existing_order, "idempotent_replay": True}

        explicit_items = validated_data.get("items")
        clear_cart_customer_id = None

        if explicit_items is None:
            # Standard Phase 8 cart-backed checkout
            cart = CartRepository.get_by_customer_id(customer_id)
            if not cart or not cart.get("items"):
                raise BadRequestError("Your cart is empty.")
            restaurant_id = cart["restaurant_id"]
            raw_items = cart["items"]
            clear_cart_customer_id = customer_id
        else:
            restaurant_id = (validated_data.get("restaurant_id") or "").strip()
            if not restaurant_id:
                raise ValidationError(
                    "Validation failed",
                    errors={"restaurant_id": ["Restaurant ID is required."]},
                )
            if not explicit_items:
                raise ValidationError(
                    "Validation failed",
                    errors={"items": ["Order must contain at least one item."]},
                )
            raw_items = explicit_items

        restaurant = RestaurantRepository.get_by_id(restaurant_id)
        if not restaurant:
            raise NotFoundError(f"Restaurant '{restaurant_id}' not found")
        if restaurant.get("account_status", "ACTIVE") != "ACTIVE":
            raise ConflictError("Restaurant is currently suspended or unavailable")
        if not restaurant.get("is_open", False):
            raise ConflictError("Restaurant is currently closed and not accepting orders")

        customer = UserRepository.get_by_id(customer_id)
        delivery_address = (validated_data.get("delivery_address") or "").strip()
        if not delivery_address and customer:
            delivery_address = (customer.get("address") or "").strip()
        if len(delivery_address) < 5:
            raise ValidationError(
                "Validation failed",
                errors={"delivery_address": ["Delivery address must be at least 5 characters."]},
            )

        merged_quantities = {}
        for entry in raw_items:
            menu_id = entry["menu_id"]
            qty = int(entry["quantity"])
            if qty <= 0:
                raise ValidationError(
                    "Validation failed",
                    errors={"items": ["Item quantity must be a positive integer."]},
                )
            merged_quantities[menu_id] = merged_quantities.get(menu_id, 0) + qty

        order_items = []
        subtotal = 0.0
        for menu_id, qty in merged_quantities.items():
            menu_item = MenuRepository.get_by_id(menu_id)
            if not menu_item or menu_item.get("restaurant_id") != restaurant_id:
                raise NotFoundError(
                    f"Menu item '{menu_id}' does not exist for restaurant '{restaurant_id}'"
                )
            if (
                not menu_item.get("availability", False)
                or menu_item.get("availability_status", "AVAILABLE") != "AVAILABLE"
            ):
                raise ConflictError(
                    f"Menu item '{menu_item['food_name']}' is currently unavailable"
                )

            unit_price = round(float(menu_item["price"]), 2)
            if unit_price <= 0:
                raise BadRequestError(
                    f"Invalid price configured for '{menu_item['food_name']}'"
                )

            item_subtotal = round(unit_price * qty, 2)
            subtotal = round(subtotal + item_subtotal, 2)
            order_items.append(
                {
                    "menu_id": menu_id,
                    "food_name": menu_item["food_name"],
                    "quantity": qty,
                    "unit_price": unit_price,
                    "subtotal": item_subtotal,
                }
            )

        delivery_fee = round(
            float(current_app.config.get("DEFAULT_DELIVERY_FEE", 35.0)), 2
        )
        tax_rate = round(float(current_app.config.get("DEFAULT_TAX_RATE", 0.0)), 4)
        tax_amount = round(subtotal * tax_rate, 2)
        total_amount = round(subtotal + delivery_fee + tax_amount, 2)

        now = _utc_now()
        payment_method = validated_data.get("payment_method", "COD")
        raw_upi_id = (validated_data.get("upi_id") or "").strip()
        upi_vpa_masked = ""
        if payment_method == "UPI" and raw_upi_id:
            clean_upi = validate_upi_vpa(raw_upi_id)
            upi_vpa_masked = mask_upi_vpa(clean_upi)

        settlement = calculate_settlement_split(
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            tax_amount=tax_amount,
            total_amount=total_amount,
        )
        if payment_method == "COD":
            initial_payment_status = "PENDING"
            settlement["settlement_status"] = "COD_COLLECT_ON_DELIVERY"
            settlement["destination_account"] = "CASH_ON_DELIVERY"
        else:
            initial_payment_status = "PAYMENT_PENDING"

        order_id = f"ORD-{uuid.uuid4().hex[:6].upper()}"
        record = {
            "order_id": order_id,
            "customer_id": customer_id,
            "customer_name": customer.get("name", "") if customer else "",
            "customer_phone": customer.get("phone", "") if customer else "",
            "restaurant_id": restaurant_id,
            "restaurant_name": restaurant.get("restaurant_name", ""),
            "restaurant_address": restaurant.get("address", ""),
            "delivery_partner_id": None,
            "items": order_items,
            "subtotal": subtotal,
            "delivery_fee": delivery_fee,
            "tax_rate": tax_rate,
            "tax_amount": tax_amount,
            "total_amount": total_amount,
            "delivery_address": delivery_address,
            "order_status": "PENDING",
            "payment_method": payment_method,
            "payment_status": initial_payment_status,
            "settlement": settlement,
            "created_at": now,
            "updated_at": now,
        }
        if upi_vpa_masked:
            record["upi_vpa_masked"] = upi_vpa_masked

        try:
            created = OrderRepository.place_order_atomically(
                order_data=record,
                idempotency_key=idempotency_key or None,
                clear_cart_customer_id=clear_cart_customer_id,
            )
            NotificationService.emit_order_placed(created)
            return {"order": created, "idempotent_replay": False}
        except ConflictError:
            if idempotency_key:
                existing_id = OrderRepository.get_idempotency_order_id(
                    customer_id, idempotency_key
                )
                if existing_id:
                    existing = OrderRepository.get_by_id(existing_id)
                    if existing:
                        return {"order": existing, "idempotent_replay": True}
            raise

    @staticmethod
    def list_customer_orders(customer_id, status=None, limit=20, cursor=None):
        page = OrderRepository.list_by_customer(
            customer_id=customer_id, status=status, limit=limit, cursor=cursor
        )
        page["items"] = OrderService._attach_order_context(page["items"])
        return page

    @staticmethod
    def _attach_order_context(orders):
        rest_cache = {}
        partner_cache = {}
        enriched = []
        for order in orders:
            rest_name = order.get("restaurant_name")
            rest_id = order.get("restaurant_id")
            if not rest_name and rest_id:
                if rest_id not in rest_cache:
                    rest = RestaurantRepository.get_by_id(rest_id)
                    rest_cache[rest_id] = rest.get("restaurant_name", "") if rest else ""
                rest_name = rest_cache.get(rest_id, "")

            partner_id = order.get("delivery_partner_id")
            partner_name = order.get("delivery_partner_name")
            if partner_id and not partner_name:
                if partner_id not in partner_cache:
                    partner = UserRepository.get_by_id(partner_id)
                    partner_cache[partner_id] = partner.get("name", "Delivery Partner") if partner else "Delivery Partner"
                partner_name = partner_cache.get(partner_id)

            delivery_status = order.get("delivery_status")
            if not delivery_status:
                if order.get("order_status") in {"PICKED_UP", "IN_TRANSIT", "OUT_FOR_DELIVERY", "DELIVERED"}:
                    delivery_status = order.get("order_status")
                elif partner_id:
                    delivery_status = "ASSIGNED"
                elif order.get("order_status") == "READY_FOR_PICKUP":
                    delivery_status = "AVAILABLE"

            enriched.append(
                {
                    **order,
                    "restaurant_name": rest_name or "",
                    "delivery_assigned": bool(partner_id),
                    "delivery_partner_name": partner_name or None,
                    "delivery_status": delivery_status,
                }
            )
        return enriched

    @staticmethod
    def _attach_restaurant_names(orders):
        return OrderService._attach_order_context(orders)

    @staticmethod
    def list_orders_for_user(current_user, status=None, limit=20, cursor=None):
        role = current_user.get("role")
        user_id = current_user["user_id"]

        if role == ROLE_CUSTOMER:
            return OrderService.list_customer_orders(
                customer_id=user_id, status=status, limit=limit, cursor=cursor
            )

        if role == ROLE_RESTAURANT:
            owned_restaurants = RestaurantRepository.list_by_owner_id(user_id)
            if not owned_restaurants:
                return {"items": [], "next_cursor": None, "has_more": False}
            if len(owned_restaurants) == 1:
                return OrderRepository.list_by_restaurant(
                    restaurant_id=owned_restaurants[0]["restaurant_id"],
                    status=status,
                    limit=limit,
                    cursor=cursor,
                )
            combined = []
            for rest in owned_restaurants:
                page = OrderRepository.list_by_restaurant(
                    restaurant_id=rest["restaurant_id"], status=status, limit=limit
                )
                combined.extend(page["items"])
            combined.sort(key=lambda o: o.get("created_at", ""), reverse=True)
            return {"items": combined[:limit], "next_cursor": None, "has_more": False}

        if role == ROLE_DELIVERY_PARTNER:
            assigned = OrderRepository.list_by_delivery_partner(
                partner_id=user_id, status=status, limit=limit
            )["items"]
            if not status or status.strip().upper() == "READY_FOR_PICKUP":
                ready = OrderRepository.list_by_status("READY_FOR_PICKUP", limit=limit)["items"]
                seen = {o["order_id"] for o in assigned}
                for item in ready:
                    if item["order_id"] not in seen and not item.get("delivery_partner_id"):
                        assigned.append(_strip_customer_pii(item))
            assigned.sort(key=lambda o: o.get("created_at", ""), reverse=True)
            return {"items": assigned[:limit], "next_cursor": None, "has_more": False}

        raise ForbiddenError("Unsupported user role.")

    @staticmethod
    def get_order_for_user(order_id, current_user):
        order = OrderRepository.get_by_id(order_id)
        if not order:
            raise NotFoundError(f"Order '{order_id}' not found")

        role = current_user.get("role")
        user_id = current_user["user_id"]

        if role == ROLE_CUSTOMER and order.get("customer_id") == user_id:
            return OrderService._attach_restaurant_names([order])[0]
        if role == ROLE_RESTAURANT:
            rest = RestaurantRepository.get_by_id(order.get("restaurant_id"))
            if rest and rest.get("owner_id") == user_id:
                return OrderService._attach_restaurant_names([order])[0]
        if role == ROLE_DELIVERY_PARTNER:
            if order.get("delivery_partner_id") == user_id:
                return OrderService._attach_restaurant_names([order])[0]
            if (
                order.get("order_status") == "READY_FOR_PICKUP"
                and not order.get("delivery_partner_id")
            ):
                return _strip_customer_pii(
                    OrderService._attach_restaurant_names([order])[0]
                )

        raise ForbiddenError("You do not have permission to view this order.")

    @staticmethod
    def update_order_status(order_id, current_user, next_status, reason=""):
        order = OrderRepository.get_by_id(order_id)
        if not order:
            raise NotFoundError(f"Order '{order_id}' not found")

        role = current_user.get("role")
        user_id = current_user["user_id"]

        if role == ROLE_CUSTOMER:
            if order.get("customer_id") != user_id:
                raise ForbiddenError("You cannot modify another customer's order.")
            if next_status != "CANCELLED":
                raise ForbiddenError("Customers can only cancel eligible orders.")
        elif role == ROLE_RESTAURANT:
            rest = RestaurantRepository.get_by_id(order.get("restaurant_id"))
            if not rest or rest.get("owner_id") != user_id:
                raise ForbiddenError("You cannot modify another restaurant's orders.")
            if next_status not in RESTAURANT_ALLOWED_TARGET_STATUSES:
                raise ForbiddenError(
                    f"Restaurants cannot transition orders to '{next_status}'."
                )
        else:
            raise ForbiddenError(
                "Delivery partners must update delivery progress via delivery endpoints."
            )

        current_status = order["order_status"]
        allowed = ALLOWED_ORDER_TRANSITIONS.get(current_status, set())
        if next_status not in allowed:
            raise ConflictError(
                f"Cannot transition order from '{current_status}' to '{next_status}'",
                errors={"allowed_transitions": sorted(allowed)},
            )

        updates = {
            "order_status": next_status,
            "updated_at": _utc_now(),
        }
        if reason:
            updates["cancellation_reason"] = reason.strip()
        if next_status == "DELIVERED" and order.get("payment_method") == "COD":
            updates["payment_status"] = "PAID"
        elif next_status in {"CANCELLED", "REJECTED"}:
            if order.get("payment_status") == "PAID":
                updates["payment_status"] = "REFUND_PENDING"
            else:
                updates["payment_status"] = "CANCELLED"

        updated = OrderRepository.update_status(order_id, current_status, updates)
        enriched = OrderService._attach_order_context([updated])[0]
        if next_status == "ACCEPTED":
            NotificationService.emit_order_accepted(enriched)
        elif next_status == "REJECTED":
            NotificationService.emit_order_rejected(enriched)
        elif next_status == "READY_FOR_PICKUP":
            NotificationService.emit_order_ready(enriched)
        elif next_status == "CANCELLED":
            NotificationService.emit_order_cancelled(enriched)
        return updated
