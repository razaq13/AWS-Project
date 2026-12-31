from flask import Blueprint, request
from flask_jwt_extended import jwt_required
from app.middleware.auth_middleware import get_authenticated_user, role_required
from app.services.payment_service import PaymentService
from app.utils.constants import ROLE_CUSTOMER
from app.utils.responses import success_response
from app.utils.validators import (
    CardPaymentInitiateSchema,
    PaymentVerifySchema,
    UpiCollectSchema,
    validate_payload,
)

payment_bp = Blueprint("payments", __name__, url_prefix="/api/payments")


@payment_bp.get("/config")
def get_payment_config():
    """Return public payment gateway status (never exposes secret keys)."""
    return success_response(
        data={"payment_config": PaymentService.get_public_config()},
        message="Payment configuration retrieved",
    )


@payment_bp.post("/upi/collect")
@role_required(ROLE_CUSTOMER)
def initiate_upi_collect():
    current_user = get_authenticated_user()
    validated = validate_payload(UpiCollectSchema, request.get_json(silent=True) or {})
    result = PaymentService.initiate_upi_collect(
        order_id=validated["order_id"],
        customer=current_user,
        upi_id=validated["upi_id"],
    )
    return success_response(
        data=result,
        message="UPI collect request sent to your UPI app",
    )


@payment_bp.post("/card/initiate")
@role_required(ROLE_CUSTOMER)
def initiate_card_payment():
    current_user = get_authenticated_user()
    validated = validate_payload(
        CardPaymentInitiateSchema, request.get_json(silent=True) or {}
    )
    result = PaymentService.initiate_card_payment(
        order_id=validated["order_id"],
        customer=current_user,
    )
    return success_response(
        data=result,
        message="Card payment order initiated",
    )


@payment_bp.post("/verify")
@role_required(ROLE_CUSTOMER)
def verify_payment():
    current_user = get_authenticated_user()
    validated = validate_payload(PaymentVerifySchema, request.get_json(silent=True) or {})
    updated_order = PaymentService.verify_signature(
        order_id=validated["order_id"],
        customer_id=current_user["user_id"],
        razorpay_order_id=validated["razorpay_order_id"],
        razorpay_payment_id=validated["razorpay_payment_id"],
        razorpay_signature=validated["razorpay_signature"],
    )
    return success_response(
        data={"order": updated_order},
        message="Payment verified and completed",
    )


@payment_bp.get("/orders/<order_id>/status")
@jwt_required()
def get_payment_status(order_id):
    current_user = get_authenticated_user()
    status_data = PaymentService.check_payment_status(order_id, current_user)
    return success_response(
        data={"payment": status_data},
        message="Payment status retrieved",
    )


@payment_bp.post("/webhook/razorpay")
def razorpay_webhook():
    raw_body = request.get_data(cache=False, as_text=False)
    signature = request.headers.get("X-Razorpay-Signature", "")
    result = PaymentService.handle_razorpay_webhook(raw_body, signature)
    return success_response(data=result, message="Webhook processed")
