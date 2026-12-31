from flask import Blueprint, request
from app.middleware.auth_middleware import get_authenticated_user, role_required
from app.services.menu_service import MenuService
from app.utils.constants import ROLE_RESTAURANT
from app.utils.responses import success_response
from app.utils.validators import (
    MenuAvailabilitySchema,
    MenuCreateSchema,
    MenuUpdateSchema,
    validate_payload,
)

menu_bp = Blueprint("menus", __name__, url_prefix="/api")


@menu_bp.get("/restaurants/<restaurant_id>/menu")
def get_restaurant_menu(restaurant_id):
    category = request.args.get("category")
    search = request.args.get("search")
    limit = request.args.get("limit", 50)
    cursor = request.args.get("cursor")
    available_only = (
        request.args.get("available_only", "false").strip().lower() in {"true", "1", "yes"}
    )
    page = MenuService.get_restaurant_menu(
        restaurant_id=restaurant_id,
        category=category,
        search=search,
        available_only=available_only,
        limit=limit,
        cursor=cursor,
    )
    items = page["items"]
    return success_response(
        data={
            "menu": items,
            "count": len(items),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Menu retrieved successfully",
    )


@menu_bp.post("/restaurants/<restaurant_id>/menu")
@role_required(ROLE_RESTAURANT)
def add_menu_item(restaurant_id):
    current_user = get_authenticated_user()
    validated = validate_payload(MenuCreateSchema, request.get_json(silent=True))
    created = MenuService.add_menu_item(
        restaurant_id, current_user["user_id"], validated
    )
    return success_response(
        data={"menu_item": created},
        message="Menu item added successfully",
        status_code=201,
    )


@menu_bp.get("/menu/<menu_id>")
def get_menu_item(menu_id):
    item = MenuService.get_menu_item(menu_id)
    return success_response(
        data={"menu_item": item},
        message="Menu item retrieved successfully",
    )


@menu_bp.put("/menu/<menu_id>")
@role_required(ROLE_RESTAURANT)
def update_menu_item(menu_id):
    current_user = get_authenticated_user()
    validated = validate_payload(MenuUpdateSchema, request.get_json(silent=True))
    updated = MenuService.update_menu_item(
        menu_id, current_user["user_id"], validated
    )
    return success_response(
        data={"menu_item": updated},
        message="Menu item updated successfully",
    )


@menu_bp.patch("/menu/<menu_id>/availability")
@role_required(ROLE_RESTAURANT)
def update_menu_availability(menu_id):
    current_user = get_authenticated_user()
    validated = validate_payload(MenuAvailabilitySchema, request.get_json(silent=True))
    updated = MenuService.update_availability(
        menu_id, current_user["user_id"], validated
    )
    return success_response(
        data={"menu_item": updated},
        message="Food availability updated successfully",
    )


@menu_bp.delete("/menu/<menu_id>")
@role_required(ROLE_RESTAURANT)
def delete_menu_item(menu_id):
    current_user = get_authenticated_user()
    deleted = MenuService.delete_menu_item(menu_id, current_user["user_id"])
    return success_response(
        data={"menu_id": deleted["menu_id"]},
        message="Menu item deleted successfully",
    )
