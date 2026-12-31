import uuid
from datetime import datetime, timezone
from app.repositories.menu_repository import MenuRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.utils.constants import (
    AVAILABILITY_AVAILABLE,
    AVAILABILITY_UNAVAILABLE,
)
from app.utils.exceptions import ForbiddenError, NotFoundError


def _utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_availability(data, default_status=AVAILABILITY_AVAILABLE):
    if "availability_status" in data:
        status = data["availability_status"]
        return (status == AVAILABILITY_AVAILABLE), status
    if "availability" in data:
        avail = bool(data["availability"])
        return avail, (AVAILABILITY_AVAILABLE if avail else AVAILABILITY_UNAVAILABLE)
    return (default_status == AVAILABILITY_AVAILABLE), default_status


def _normalize_menu_item(item):
    if not item:
        return None
    avail = bool(item.get("availability", True))
    status = item.get(
        "availability_status",
        AVAILABILITY_AVAILABLE if avail else AVAILABILITY_UNAVAILABLE,
    )
    return {
        **item,
        "availability": avail,
        "availability_status": status,
    }


class MenuService:
    """Business logic for restaurant food menu management with owner verification."""

    @staticmethod
    def get_restaurant_menu(
        restaurant_id,
        category=None,
        search=None,
        available_only=False,
        limit=50,
        cursor=None,
    ):
        if not RestaurantRepository.get_by_id(restaurant_id):
            raise NotFoundError(f"Restaurant '{restaurant_id}' not found")
        page = MenuRepository.list_by_restaurant(
            restaurant_id=restaurant_id,
            category=category,
            search=search,
            available_only=available_only,
            limit=limit,
            cursor=cursor,
        )
        items = [_normalize_menu_item(i) for i in page["items"]]
        if available_only:
            items = [
                i
                for i in items
                if i["availability"] and i["availability_status"] == AVAILABILITY_AVAILABLE
            ]
        return {
            **page,
            "items": items,
        }

    @staticmethod
    def get_menu_item(menu_id):
        item = MenuRepository.get_by_id(menu_id)
        if not item:
            raise NotFoundError(f"Menu item '{menu_id}' not found")
        return _normalize_menu_item(item)

    @staticmethod
    def add_menu_item(restaurant_id, owner_id, validated_data):
        restaurant = RestaurantRepository.get_by_id(restaurant_id)
        if not restaurant:
            raise NotFoundError(f"Restaurant '{restaurant_id}' not found")
        if restaurant.get("owner_id") != owner_id:
            raise ForbiddenError("You cannot add menu items to another restaurant.")

        now = _utc_now()
        menu_id = f"menu-{uuid.uuid4().hex[:8]}"
        avail, avail_status = _resolve_availability(validated_data)
        record = {
            "menu_id": menu_id,
            "restaurant_id": restaurant_id,
            "food_name": validated_data["food_name"].strip(),
            "description": validated_data.get("description", "").strip(),
            "category": validated_data["category"].strip(),
            "price": round(float(validated_data["price"]), 2),
            "image_url": validated_data.get("image_url", "").strip(),
            "availability": avail,
            "availability_status": avail_status,
            "created_at": now,
            "updated_at": now,
        }
        return MenuRepository.create(record)

    @staticmethod
    def _verify_menu_owner(menu_id, owner_id):
        item = MenuRepository.get_by_id(menu_id)
        if not item:
            raise NotFoundError(f"Menu item '{menu_id}' not found")
        restaurant = RestaurantRepository.get_by_id(item["restaurant_id"])
        if not restaurant or restaurant.get("owner_id") != owner_id:
            raise ForbiddenError("You cannot modify another restaurant's menu item.")
        return item

    @staticmethod
    def update_menu_item(menu_id, owner_id, validated_data):
        item = MenuService._verify_menu_owner(menu_id, owner_id)
        cleaned = {}
        for key, value in validated_data.items():
            if key in {"availability", "availability_status"}:
                continue
            if key == "price":
                cleaned[key] = round(float(value), 2)
            elif isinstance(value, str):
                cleaned[key] = value.strip()
            else:
                cleaned[key] = value

        if "availability" in validated_data or "availability_status" in validated_data:
            avail, avail_status = _resolve_availability(validated_data)
            cleaned["availability"] = avail
            cleaned["availability_status"] = avail_status

        cleaned["updated_at"] = _utc_now()
        updated = MenuRepository.update(item["restaurant_id"], menu_id, cleaned)
        return _normalize_menu_item(updated)

    @staticmethod
    def update_availability(menu_id, owner_id, validated_data):
        item = MenuService._verify_menu_owner(menu_id, owner_id)
        avail, avail_status = _resolve_availability(validated_data)
        updated = MenuRepository.update(
            item["restaurant_id"],
            menu_id,
            {
                "availability": avail,
                "availability_status": avail_status,
                "updated_at": _utc_now(),
            },
        )
        return _normalize_menu_item(updated)

    @staticmethod
    def delete_menu_item(menu_id, owner_id):
        item = MenuService._verify_menu_owner(menu_id, owner_id)
        return MenuRepository.delete(item["restaurant_id"], menu_id)
