import uuid
from datetime import datetime, timezone
from app.repositories.menu_repository import MenuRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.utils.exceptions import ConflictError, ForbiddenError, NotFoundError


def _utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today_utc_prefix():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class RestaurantService:
    """Business logic for restaurant discovery, dashboard analytics, and owner management."""

    @staticmethod
    def list_restaurants(cuisine=None, search=None, is_open=None, limit=20, cursor=None):
        return RestaurantRepository.list_paginated(
            cuisine=cuisine,
            search=search,
            is_open=is_open,
            limit=limit,
            cursor=cursor,
        )

    @staticmethod
    def get_restaurant(restaurant_id):
        restaurant = RestaurantRepository.get_by_id(restaurant_id)
        if not restaurant:
            raise NotFoundError(f"Restaurant '{restaurant_id}' not found")
        return restaurant

    @staticmethod
    def create_restaurant(owner_id, validated_data):
        existing = RestaurantRepository.list_by_owner_id(owner_id)
        if existing:
            raise ConflictError("You already have a registered restaurant profile.")

        now = _utc_now()
        restaurant_id = f"rest-{uuid.uuid4().hex[:8]}"
        record = {
            "restaurant_id": restaurant_id,
            "owner_id": owner_id,
            "restaurant_name": validated_data["restaurant_name"].strip(),
            "description": validated_data["description"].strip(),
            "address": validated_data["address"].strip(),
            "cuisine": validated_data["cuisine"].strip(),
            "contact_number": validated_data.get("contact_number", "").strip(),
            "image_url": validated_data.get("image_url", "").strip(),
            "is_open": bool(validated_data.get("is_open", True)),
            "rating": 4.6,
            "created_at": now,
            "updated_at": now,
        }
        return RestaurantRepository.create(record)

    @staticmethod
    def _verify_owner(restaurant_id, owner_id):
        restaurant = RestaurantRepository.get_by_id(restaurant_id)
        if not restaurant:
            raise NotFoundError(f"Restaurant '{restaurant_id}' not found")
        if restaurant.get("owner_id") != owner_id:
            raise ForbiddenError("You do not own this restaurant.")
        return restaurant

    @staticmethod
    def update_restaurant(restaurant_id, owner_id, validated_data):
        RestaurantService._verify_owner(restaurant_id, owner_id)
        cleaned = {
            k: v.strip() if isinstance(v, str) else v
            for k, v in validated_data.items()
        }
        cleaned["updated_at"] = _utc_now()
        return RestaurantRepository.update(restaurant_id, cleaned)

    @staticmethod
    def update_status(restaurant_id, owner_id, is_open):
        RestaurantService._verify_owner(restaurant_id, owner_id)
        return RestaurantRepository.update(
            restaurant_id,
            {"is_open": bool(is_open), "updated_at": _utc_now()},
        )

    @staticmethod
    def delete_restaurant(restaurant_id, owner_id):
        RestaurantService._verify_owner(restaurant_id, owner_id)
        return RestaurantRepository.delete(restaurant_id)

    @staticmethod
    def _get_owned_restaurant(owner_id):
        owned = RestaurantRepository.list_by_owner_id(owner_id)
        return owned[0] if owned else None

    @staticmethod
    def get_owner_dashboard(owner_id):
        restaurant = RestaurantService._get_owned_restaurant(owner_id)
        if not restaurant:
            return {
                "restaurant": None,
                "stats": {
                    "total_orders": 0,
                    "todays_orders": 0,
                    "total_menu_items": 0,
                    "available_menu_items": 0,
                    "pending_orders": 0,
                    "completed_orders": 0,
                    "revenue": 0.0,
                    "is_open": False,
                },
                "recent_orders": [],
            }

        rest_id = restaurant["restaurant_id"]
        menus = MenuRepository.list_by_restaurant(rest_id, limit=100)["items"]
        orders = OrderRepository.list_by_restaurant(rest_id, limit=100)["items"]
        today_prefix = _today_utc_prefix()

        available_items = [
            m
            for m in menus
            if m.get("availability") is True
            and m.get("availability_status", "AVAILABLE") == "AVAILABLE"
        ]
        pending_orders = [
            o for o in orders if o.get("order_status") in {"PENDING", "PLACED"}
        ]
        completed_orders = [o for o in orders if o.get("order_status") == "DELIVERED"]
        todays_orders = [
            o for o in orders if str(o.get("created_at", "")).startswith(today_prefix)
        ]
        revenue = round(
            sum(
                float(o.get("subtotal", o.get("total_amount", 0)))
                for o in orders
                if o.get("order_status") not in {"CANCELLED", "REJECTED"}
            ),
            2,
        )

        enriched_orders = RestaurantService._enrich_orders_with_customer(orders[:10])
        return {
            "restaurant": restaurant,
            "stats": {
                "total_orders": len(orders),
                "todays_orders": len(todays_orders),
                "total_menu_items": len(menus),
                "available_menu_items": len(available_items),
                "pending_orders": len(pending_orders),
                "completed_orders": len(completed_orders),
                "revenue": revenue,
                "is_open": bool(restaurant.get("is_open", False)),
            },
            "recent_orders": enriched_orders,
        }

    @staticmethod
    def _enrich_orders_with_customer(orders):
        cache = {}
        partner_cache = {}
        enriched = []
        for order in orders:
            cust_id = order.get("customer_id")
            if cust_id and cust_id not in cache:
                cust = UserRepository.get_by_id(cust_id)
                cache[cust_id] = {
                    "name": cust.get("name", "Customer") if cust else "Customer",
                    "phone": cust.get("phone", "") if cust else "",
                }
            info = cache.get(cust_id, {"name": "Customer", "phone": ""})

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

            enriched.append(
                {
                    **order,
                    "customer_name": info["name"],
                    "customer_phone": info["phone"],
                    "delivery_assigned": bool(partner_id),
                    "delivery_partner_name": partner_name or None,
                    "delivery_status": delivery_status,
                }
            )
        return enriched

    @staticmethod
    def get_owner_orders(owner_id, status=None, limit=50, cursor=None):
        restaurant = RestaurantService._get_owned_restaurant(owner_id)
        if not restaurant:
            raise NotFoundError("No restaurant profile found for this account.")
        page = OrderRepository.list_by_restaurant(
            restaurant_id=restaurant["restaurant_id"],
            status=status,
            limit=limit,
            cursor=cursor,
        )
        return {
            "restaurant": restaurant,
            "items": RestaurantService._enrich_orders_with_customer(page["items"]),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        }

    @staticmethod
    def get_owner_menu(owner_id, category=None, search=None, limit=100, cursor=None):
        restaurant = RestaurantService._get_owned_restaurant(owner_id)
        if not restaurant:
            raise NotFoundError("No restaurant profile found for this account.")
        page = MenuRepository.list_by_restaurant(
            restaurant_id=restaurant["restaurant_id"],
            category=category,
            search=search,
            available_only=False,
            limit=limit,
            cursor=cursor,
        )
        return {
            "restaurant": restaurant,
            "items": page["items"],
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        }
