from datetime import datetime, timezone
from flask import current_app
from app.repositories.cart_repository import CartRepository
from app.repositories.menu_repository import MenuRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.utils.exceptions import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    ValidationError,
)


def _utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _pricing_config():
    delivery_fee = round(float(current_app.config.get("DEFAULT_DELIVERY_FEE", 35.0)), 2)
    tax_rate = round(float(current_app.config.get("DEFAULT_TAX_RATE", 0.0)), 4)
    return delivery_fee, tax_rate


class CartService:
    """Server-side customer cart and checkout calculation service backed by DynamoDB."""

    @staticmethod
    def _empty_cart_payload(customer_id):
        return {
            "customer_id": customer_id,
            "restaurant_id": None,
            "restaurant": None,
            "items": [],
            "item_count": 0,
            "subtotal": 0.0,
        }

    @staticmethod
    def get_cart(customer_id):
        stored = CartRepository.get_by_customer_id(customer_id)
        if not stored or not stored.get("items"):
            return CartService._empty_cart_payload(customer_id)

        restaurant_id = stored.get("restaurant_id")
        restaurant = (
            RestaurantRepository.get_by_id(restaurant_id) if restaurant_id else None
        )

        enriched_items = []
        subtotal = 0.0
        item_count = 0

        for entry in stored.get("items", []):
            menu_id = entry["menu_id"]
            qty = int(entry.get("quantity", 1))
            menu_item = MenuRepository.get_by_id(menu_id)
            if not menu_item:
                continue
            unit_price = round(float(menu_item["price"]), 2)
            line_subtotal = round(unit_price * qty, 2)
            subtotal = round(subtotal + line_subtotal, 2)
            item_count += qty
            is_available = (
                bool(menu_item.get("availability", False))
                and menu_item.get("availability_status", "AVAILABLE") == "AVAILABLE"
            )
            enriched_items.append(
                {
                    "menu_id": menu_id,
                    "restaurant_id": menu_item["restaurant_id"],
                    "food_name": menu_item["food_name"],
                    "category": menu_item.get("category", ""),
                    "image_url": menu_item.get("image_url", ""),
                    "unit_price": unit_price,
                    "price": unit_price,
                    "quantity": qty,
                    "subtotal": line_subtotal,
                    "availability": is_available,
                    "availability_status": menu_item.get(
                        "availability_status",
                        "AVAILABLE" if is_available else "UNAVAILABLE",
                    ),
                }
            )

        if not enriched_items:
            CartRepository.clear_cart(customer_id)
            return CartService._empty_cart_payload(customer_id)

        return {
            "customer_id": customer_id,
            "restaurant_id": restaurant_id,
            "restaurant": restaurant,
            "items": enriched_items,
            "item_count": item_count,
            "subtotal": subtotal,
            "updated_at": stored.get("updated_at"),
        }

    @staticmethod
    def _validate_available_menu_item(menu_id, expected_restaurant_id=""):
        menu_item = MenuRepository.get_by_id(menu_id)
        if not menu_item:
            raise NotFoundError(f"Menu item '{menu_id}' not found.")
        if (
            expected_restaurant_id
            and menu_item.get("restaurant_id") != expected_restaurant_id
        ):
            raise NotFoundError(
                f"Menu item '{menu_id}' does not belong to restaurant '{expected_restaurant_id}'."
            )

        restaurant = RestaurantRepository.get_by_id(menu_item["restaurant_id"])
        if not restaurant:
            raise NotFoundError("Restaurant for this menu item was not found.")
        if restaurant.get("account_status", "ACTIVE") != "ACTIVE":
            raise ConflictError("Restaurant is currently suspended or unavailable.")
        if not restaurant.get("is_open", False):
            raise ConflictError("Restaurant is currently closed and not accepting orders.")

        if (
            not menu_item.get("availability", False)
            or menu_item.get("availability_status", "AVAILABLE") != "AVAILABLE"
        ):
            raise ConflictError(
                f"Menu item '{menu_item['food_name']}' is currently unavailable."
            )
        return menu_item, restaurant

    @staticmethod
    def add_item(customer_id, validated_data):
        menu_id = validated_data["menu_id"]
        qty = int(validated_data.get("quantity", 1))
        expected_rest_id = (validated_data.get("restaurant_id") or "").strip()

        menu_item, restaurant = CartService._validate_available_menu_item(
            menu_id, expected_rest_id
        )
        rest_id = restaurant["restaurant_id"]

        existing_cart = CartRepository.get_by_customer_id(customer_id)
        existing_items = existing_cart.get("items", []) if existing_cart else []
        existing_rest_id = existing_cart.get("restaurant_id") if existing_cart else None

        if existing_items and existing_rest_id and existing_rest_id != rest_id:
            raise ConflictError(
                "Your cart already contains items from another restaurant. Clear your cart before adding items from a different restaurant."
            )

        updated_items = []
        found = False
        for entry in existing_items:
            if entry["menu_id"] == menu_id:
                new_qty = int(entry["quantity"]) + qty
                if new_qty > 50:
                    raise ValidationError(
                        "Validation failed",
                        errors={"quantity": ["Maximum quantity per item is 50."]},
                    )
                updated_items.append({"menu_id": menu_id, "quantity": new_qty})
                found = True
            else:
                updated_items.append(
                    {"menu_id": entry["menu_id"], "quantity": int(entry["quantity"])}
                )

        if not found:
            updated_items.append({"menu_id": menu_id, "quantity": qty})

        now = _utc_now()
        CartRepository.save_cart(
            {
                "customer_id": customer_id,
                "restaurant_id": rest_id,
                "items": updated_items,
                "created_at": (existing_cart or {}).get("created_at", now),
                "updated_at": now,
            }
        )
        return CartService.get_cart(customer_id)

    @staticmethod
    def update_item_quantity(customer_id, item_id, quantity):
        stored = CartRepository.get_by_customer_id(customer_id)
        if not stored or not stored.get("items"):
            raise NotFoundError("Item not found in your cart.")

        CartService._validate_available_menu_item(item_id, stored.get("restaurant_id", ""))

        found = False
        updated_items = []
        for entry in stored["items"]:
            if entry["menu_id"] == item_id:
                updated_items.append({"menu_id": item_id, "quantity": int(quantity)})
                found = True
            else:
                updated_items.append(
                    {"menu_id": entry["menu_id"], "quantity": int(entry["quantity"])}
                )

        if not found:
            raise NotFoundError("Item not found in your cart.")

        CartRepository.save_cart(
            {
                **stored,
                "items": updated_items,
                "updated_at": _utc_now(),
            }
        )
        return CartService.get_cart(customer_id)

    @staticmethod
    def remove_item(customer_id, item_id):
        stored = CartRepository.get_by_customer_id(customer_id)
        if not stored or not stored.get("items"):
            raise NotFoundError("Item not found in your cart.")

        remaining = [
            {"menu_id": e["menu_id"], "quantity": int(e["quantity"])}
            for e in stored["items"]
            if e["menu_id"] != item_id
        ]
        if len(remaining) == len(stored["items"]):
            raise NotFoundError("Item not found in your cart.")

        if not remaining:
            CartRepository.clear_cart(customer_id)
            return CartService._empty_cart_payload(customer_id)

        CartRepository.save_cart(
            {
                **stored,
                "items": remaining,
                "updated_at": _utc_now(),
            }
        )
        return CartService.get_cart(customer_id)

    @staticmethod
    def clear_cart(customer_id):
        CartRepository.clear_cart(customer_id)
        return CartService._empty_cart_payload(customer_id)

    @staticmethod
    def checkout_preview(customer_id, validated_data):
        cart = CartService.get_cart(customer_id)
        if not cart["items"]:
            raise BadRequestError("Your cart is empty.")

        restaurant = RestaurantRepository.get_by_id(cart["restaurant_id"])
        if not restaurant:
            raise NotFoundError("Restaurant for this cart no longer exists.")
        if not restaurant.get("is_open", False):
            raise ConflictError("Restaurant is currently closed and not accepting orders.")

        for item in cart["items"]:
            if not item.get("availability"):
                raise ConflictError(
                    f"Menu item '{item['food_name']}' is currently unavailable. Remove it to proceed."
                )

        customer = UserRepository.get_by_id(customer_id)
        address = (validated_data.get("delivery_address") or "").strip()
        if not address and customer:
            address = (customer.get("address") or "").strip()

        delivery_fee, tax_rate = _pricing_config()
        subtotal = round(float(cart["subtotal"]), 2)
        tax_amount = round(subtotal * tax_rate, 2)
        total_amount = round(subtotal + delivery_fee + tax_amount, 2)

        return {
            "restaurant": restaurant,
            "items": cart["items"],
            "item_count": cart["item_count"],
            "subtotal": subtotal,
            "delivery_fee": delivery_fee,
            "tax_rate": tax_rate,
            "tax_amount": tax_amount,
            "total_amount": total_amount,
            "delivery_address": address,
            "contact_phone": customer.get("phone", "") if customer else "",
            "customer_name": customer.get("name", "") if customer else "",
            "payment_method": validated_data.get("payment_method", "COD"),
        }
