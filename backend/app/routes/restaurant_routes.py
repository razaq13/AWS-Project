from flask import Blueprint, request
from app.middleware.auth_middleware import get_authenticated_user, role_required
from app.services.restaurant_service import RestaurantService
from app.utils.constants import ROLE_RESTAURANT
from app.utils.responses import success_response
from app.utils.validators import (
    RestaurantCreateSchema,
    RestaurantStatusSchema,
    RestaurantUpdateSchema,
    validate_payload,
)

restaurant_bp = Blueprint("restaurants", __name__, url_prefix="/api/restaurants")
owner_restaurant_bp = Blueprint(
    "owner_restaurant", __name__, url_prefix="/api/restaurant"
)


def _parse_limit(raw_val, default=50):
    try:
        return int(raw_val if raw_val is not None else default)
    except (TypeError, ValueError):
        return default


@restaurant_bp.get("")
def list_restaurants():
    cuisine = request.args.get("cuisine")
    search = request.args.get("search")
    limit = request.args.get("limit", 20)
    cursor = request.args.get("cursor")
    is_open_param = request.args.get("is_open")
    is_open = None
    if is_open_param is not None:
        is_open = is_open_param.strip().lower() in {"true", "1", "yes"}

    page = RestaurantService.list_restaurants(
        cuisine=cuisine, search=search, is_open=is_open, limit=limit, cursor=cursor
    )
    items = page["items"]
    return success_response(
        data={
            "restaurants": items,
            "count": len(items),
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        },
        message="Restaurants retrieved successfully",
    )


@restaurant_bp.get("/<restaurant_id>")
def get_restaurant(restaurant_id):
    restaurant = RestaurantService.get_restaurant(restaurant_id)
    return success_response(
        data={"restaurant": restaurant},
        message="Restaurant retrieved successfully",
    )


@restaurant_bp.post("")
@role_required(ROLE_RESTAURANT)
def create_restaurant():
    current_user = get_authenticated_user()
    validated = validate_payload(RestaurantCreateSchema, request.get_json(silent=True))
    created = RestaurantService.create_restaurant(current_user["user_id"], validated)
    return success_response(
        data={"restaurant": created},
        message="Restaurant created successfully",
        status_code=201,
    )


@restaurant_bp.put("/<restaurant_id>")
@role_required(ROLE_RESTAURANT)
def update_restaurant(restaurant_id):
    current_user = get_authenticated_user()
    validated = validate_payload(RestaurantUpdateSchema, request.get_json(silent=True))
    updated = RestaurantService.update_restaurant(
        restaurant_id, current_user["user_id"], validated
    )
    return success_response(
        data={"restaurant": updated},
        message="Restaurant updated successfully",
    )


@restaurant_bp.patch("/<restaurant_id>/status")
@role_required(ROLE_RESTAURANT)
def update_restaurant_status(restaurant_id):
    current_user = get_authenticated_user()
    validated = validate_payload(RestaurantStatusSchema, request.get_json(silent=True))
    updated = RestaurantService.update_status(
        restaurant_id, current_user["user_id"], validated["is_open"]
    )
    return success_response(
        data={"restaurant": updated},
        message="Restaurant opening status updated successfully",
    )


@restaurant_bp.delete("/<restaurant_id>")
@role_required(ROLE_RESTAURANT)
def delete_restaurant(restaurant_id):
    current_user = get_authenticated_user()
    deleted = RestaurantService.delete_restaurant(restaurant_id, current_user["user_id"])
    return success_response(
        data={"restaurant_id": deleted["restaurant_id"]},
        message="Restaurant deleted successfully",
    )


@owner_restaurant_bp.get("/dashboard")
@role_required(ROLE_RESTAURANT)
def owner_dashboard():
    current_user = get_authenticated_user()
    dashboard_data = RestaurantService.get_owner_dashboard(current_user["user_id"])
    return success_response(
        data=dashboard_data,
        message="Restaurant dashboard retrieved successfully",
    )


@owner_restaurant_bp.get("/orders")
@role_required(ROLE_RESTAURANT)
def owner_orders():
    current_user = get_authenticated_user()
    status = request.args.get("status")
    limit = _parse_limit(request.args.get("limit"), 50)
    cursor = request.args.get("cursor")
    result = RestaurantService.get_owner_orders(
        owner_id=current_user["user_id"],
        status=status,
        limit=limit,
        cursor=cursor,
    )
    return success_response(
        data={
            "restaurant": result["restaurant"],
            "orders": result["items"],
            "count": len(result["items"]),
            "next_cursor": result["next_cursor"],
            "has_more": result["has_more"],
        },
        message="Restaurant orders retrieved successfully",
    )


@owner_restaurant_bp.get("/menu")
@role_required(ROLE_RESTAURANT)
def owner_menu():
    current_user = get_authenticated_user()
    category = request.args.get("category")
    search = request.args.get("search")
    limit = _parse_limit(request.args.get("limit"), 100)
    cursor = request.args.get("cursor")
    result = RestaurantService.get_owner_menu(
        owner_id=current_user["user_id"],
        category=category,
        search=search,
        limit=limit,
        cursor=cursor,
    )
    return success_response(
        data={
            "restaurant": result["restaurant"],
            "menu": result["items"],
            "count": len(result["items"]),
            "next_cursor": result["next_cursor"],
            "has_more": result["has_more"],
        },
        message="Restaurant menu retrieved successfully",
    )
