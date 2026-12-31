from flask import Blueprint, request
from app.middleware.auth_middleware import get_authenticated_user, role_required
from app.services.cart_service import CartService
from app.utils.constants import ROLE_CUSTOMER
from app.utils.responses import success_response
from app.utils.validators import CheckoutPreviewSchema, validate_payload

checkout_bp = Blueprint("checkout", __name__, url_prefix="/api/checkout")


@checkout_bp.post("/preview")
@role_required(ROLE_CUSTOMER)
def preview_checkout():
    current_user = get_authenticated_user()
    validated = validate_payload(
        CheckoutPreviewSchema, request.get_json(silent=True) or {}
    )
    preview = CartService.checkout_preview(current_user["user_id"], validated)
    return success_response(
        data={"checkout": preview},
        message="Checkout preview calculated successfully",
    )
