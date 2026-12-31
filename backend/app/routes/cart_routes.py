from flask import Blueprint, request
from app.middleware.auth_middleware import get_authenticated_user, role_required
from app.services.cart_service import CartService
from app.utils.constants import ROLE_CUSTOMER
from app.utils.responses import success_response
from app.utils.validators import (
    CartAddItemSchema,
    CartUpdateItemSchema,
    validate_payload,
)

cart_bp = Blueprint("cart", __name__, url_prefix="/api/cart")


@cart_bp.get("")
@role_required(ROLE_CUSTOMER)
def get_cart():
    current_user = get_authenticated_user()
    cart = CartService.get_cart(current_user["user_id"])
    return success_response(
        data={"cart": cart},
        message="Cart retrieved successfully",
    )


@cart_bp.post("/items")
@role_required(ROLE_CUSTOMER)
def add_cart_item():
    current_user = get_authenticated_user()
    validated = validate_payload(CartAddItemSchema, request.get_json(silent=True))
    cart = CartService.add_item(current_user["user_id"], validated)
    return success_response(
        data={"cart": cart},
        message="Item added to cart",
        status_code=201,
    )


@cart_bp.put("/items/<item_id>")
@role_required(ROLE_CUSTOMER)
def update_cart_item(item_id):
    current_user = get_authenticated_user()
    validated = validate_payload(CartUpdateItemSchema, request.get_json(silent=True))
    cart = CartService.update_item_quantity(
        current_user["user_id"], item_id, validated["quantity"]
    )
    return success_response(
        data={"cart": cart},
        message="Cart item quantity updated",
    )


@cart_bp.delete("/items/<item_id>")
@role_required(ROLE_CUSTOMER)
def remove_cart_item(item_id):
    current_user = get_authenticated_user()
    cart = CartService.remove_item(current_user["user_id"], item_id)
    return success_response(
        data={"cart": cart},
        message="Item removed from cart",
    )


@cart_bp.delete("")
@role_required(ROLE_CUSTOMER)
def clear_cart():
    current_user = get_authenticated_user()
    cart = CartService.clear_cart(current_user["user_id"])
    return success_response(
        data={"cart": cart},
        message="Cart cleared successfully",
    )
