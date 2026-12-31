"""
Real payment gateway integration (Razorpay API) with UPI Collect Request flow,
HMAC-SHA256 signature/webhook verification, and marketplace settlement tracking.

Money Flow (Swiggy/Zomato-style Marketplace Model):
  Customer UPI/Card
    -> Razorpay Nodal / Escrow Account (RBI-regulated)
    -> Settlement Split:
         1. Restaurant Payout (subtotal - platform_commission)
         2. Delivery Partner Payout (delivery_fee)
         3. Platform Commission + Tax (platform revenue / GST bucket)

IMPORTANT:
  Live INR collection requires real merchant credentials in backend/.env:
    RAZORPAY_KEY_ID=...
    RAZORPAY_KEY_SECRET=...
    RAZORPAY_WEBHOOK_SECRET=...
  When credentials are not configured, online payment endpoints return 503
  and never simulate or fake a successful payment.
"""

import base64
import hashlib
import hmac
import json
import logging
import re
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import current_app

from app.repositories.order_repository import OrderRepository
from app.utils.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ServiceUnavailableError,
    ValidationError,
)

logger = logging.getLogger(__name__)

RAZORPAY_API_BASE = "https://api.razorpay.com/v1"
UPI_VPA_RE = re.compile(r"^[a-zA-Z0-9._\-]{2,256}@[a-zA-Z]{2,64}$")


def _utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_upi_vpa(upi_id: str) -> str:
    cleaned = (upi_id or "").strip().lower()
    if not cleaned or not UPI_VPA_RE.match(cleaned):
        raise ValidationError(
            "Validation failed",
            errors={
                "upi_id": [
                    "Enter a valid UPI ID (for example: name@okaxis, 9876543210@ybl, name@paytm)."
                ]
            },
        )
    return cleaned


def mask_upi_vpa(upi_id: str) -> str:
    if not upi_id or "@" not in upi_id:
        return ""
    handle, provider = upi_id.split("@", 1)
    if len(handle) <= 2:
        masked = handle[0] + "*"
    else:
        masked = handle[:2] + "*" * min(len(handle) - 3, 5) + handle[-1]
    return f"{masked}@{provider}"


def calculate_settlement_split(subtotal, delivery_fee, tax_amount, total_amount):
    """Calculate Swiggy/Zomato-style escrow split breakdown for an order."""
    sub = round(float(subtotal or 0), 2)
    deliv = round(float(delivery_fee or 0), 2)
    tax = round(float(tax_amount or 0), 2)
    total = round(float(total_amount or (sub + deliv + tax)), 2)

    commission_rate = float(current_app.config.get("PLATFORM_COMMISSION_RATE", 0.15))
    commission_rate = max(0.0, min(commission_rate, 0.50))

    platform_commission = round(sub * commission_rate, 2)
    restaurant_payout = round(max(0.0, sub - platform_commission), 2)
    delivery_partner_payout = deliv

    return {
        "gross_amount": total,
        "currency": "INR",
        "destination_account": "PAYMENT_GATEWAY_ESCROW",
        "settlement_model": "MARKETPLACE_SPLIT",
        "platform_commission_rate": commission_rate,
        "platform_commission": platform_commission,
        "restaurant_payout": restaurant_payout,
        "delivery_partner_payout": delivery_partner_payout,
        "tax_collected": tax,
        "settlement_status": "PENDING_CAPTURE",
    }


def _get_gateway_credentials():
    key_id = (current_app.config.get("RAZORPAY_KEY_ID") or "").strip()
    key_secret = (current_app.config.get("RAZORPAY_KEY_SECRET") or "").strip()
    webhook_secret = (current_app.config.get("RAZORPAY_WEBHOOK_SECRET") or "").strip()
    return key_id, key_secret, webhook_secret


def _is_gateway_configured() -> bool:
    key_id, key_secret, _ = _get_gateway_credentials()
    return bool(key_id and key_secret)


def _gateway_mode() -> str:
    key_id, key_secret, _ = _get_gateway_credentials()
    if not key_id or not key_secret:
        return "unconfigured"
    if key_id.startswith("rzp_live_"):
        return "live"
    if key_id.startswith("rzp_test_"):
        return "test"
    return "custom"


def _require_gateway_credentials():
    key_id, key_secret, _ = _get_gateway_credentials()
    if not key_id or not key_secret:
        raise ServiceUnavailableError(
            "Online payment gateway is not configured on the server. "
            "Add RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET to backend/.env to enable real UPI/Card payments, "
            "or choose Cash on Delivery."
        )
    return key_id, key_secret


def _razorpay_request(method: str, path: str, payload=None):
    key_id, key_secret = _require_gateway_credentials()
    auth_raw = f"{key_id}:{key_secret}".encode("utf-8")
    auth_header = "Basic " + base64.b64encode(auth_raw).decode("ascii")

    url = f"{RAZORPAY_API_BASE}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = Request(
        url=url,
        data=data,
        method=method.upper(),
        headers={
            "Authorization": auth_header,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "CraveCloud-PaymentService/1.0",
        },
    )

    try:
        with urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else {}
    except HTTPError as exc:
        raw_err = exc.read().decode("utf-8", errors="ignore")
        logger.warning("Razorpay API error %s on %s: %s", exc.code, path, raw_err[:500])
        message = "Payment gateway rejected the request."
        try:
            err_json = json.loads(raw_err)
            desc = err_json.get("error", {}).get("description")
            if desc:
                message = desc
        except Exception:
            pass
        if 400 <= exc.code < 500:
            raise BadRequestError(message) from exc
        raise ServiceUnavailableError(message) from exc
    except URLError as exc:
        logger.error("Unable to reach Razorpay API: %s", exc)
        raise ServiceUnavailableError(
            "Unable to reach payment gateway right now. Please retry."
        ) from exc


def _update_order_payment_fields(order_id: str, updates: dict):
    """Persist payment updates onto the order record in DynamoDB."""
    table = OrderRepository._table()
    from app.aws.dynamodb import to_dynamodb, translate_dynamodb_error
    from botocore.exceptions import BotoCoreError, ClientError

    fields_map = {**updates, "updated_at": _utc_now()}
    expr_names = {}
    expr_values = {}
    clauses = []
    for idx, (k, v) in enumerate(fields_map.items()):
        if v is None:
            continue
        expr_names[f"#f{idx}"] = k
        expr_values[f":v{idx}"] = to_dynamodb(v)
        clauses.append(f"#f{idx} = :v{idx}")

    if not clauses:
        return OrderRepository.get_by_id(order_id)

    try:
        resp = table.update_item(
            Key={"order_id": order_id},
            UpdateExpression="SET " + ", ".join(clauses),
            ExpressionAttributeNames=expr_names,
            ExpressionAttributeValues=expr_values,
            ReturnValues="ALL_NEW",
        )
        from app.aws.dynamodb import from_dynamodb

        return from_dynamodb(resp.get("Attributes", {}))
    except (ClientError, BotoCoreError) as exc:
        translate_dynamodb_error(exc, operation="update_order_payment")


class PaymentService:
    """Server-authoritative payment initiation, verification, and status polling."""

    @staticmethod
    def get_public_config():
        key_id, _, _ = _get_gateway_credentials()
        mode = _gateway_mode()
        return {
            "gateway": "razorpay",
            "online_payments_enabled": _is_gateway_configured(),
            "mode": mode,
            "key_id": key_id if key_id else None,
            "merchant_name": current_app.config.get("PLATFORM_MERCHANT_NAME", "CraveCloud"),
            "platform_commission_rate": float(
                current_app.config.get("PLATFORM_COMMISSION_RATE", 0.15)
            ),
            "supported_methods": ["UPI", "CARD", "COD"],
        }

    @staticmethod
    def _ensure_payable_order(order_id: str, customer_id: str):
        order = OrderRepository.get_by_id(order_id)
        if not order:
            raise NotFoundError(f"Order '{order_id}' not found")
        if order.get("customer_id") != customer_id:
            raise ForbiddenError("You do not have permission to pay for this order.")
        if order.get("payment_status") == "PAID":
            raise ConflictError("This order has already been paid.")
        if order.get("order_status") in {"CANCELLED", "REJECTED"}:
            raise ConflictError("Cancelled or rejected orders cannot be paid.")
        return order

    @staticmethod
    def initiate_upi_collect(order_id: str, customer: dict, upi_id: str):
        clean_vpa = validate_upi_vpa(upi_id)
        order = PaymentService._ensure_payable_order(order_id, customer["user_id"])
        key_id, _ = _require_gateway_credentials()

        amount_paise = int(round(float(order["total_amount"]) * 100))
        if amount_paise < 100:
            raise BadRequestError("Minimum online payment amount is INR 1.00.")

        rzp_order_id = order.get("gateway_order_id")
        if not rzp_order_id:
            rzp_order = _razorpay_request(
                "POST",
                "/orders",
                {
                    "amount": amount_paise,
                    "currency": "INR",
                    "receipt": order["order_id"],
                    "notes": {
                        "order_id": order["order_id"],
                        "customer_id": customer["user_id"],
                        "restaurant_id": order.get("restaurant_id", ""),
                    },
                },
            )
            rzp_order_id = rzp_order.get("id")
            if not rzp_order_id:
                raise ServiceUnavailableError("Payment gateway did not return an order reference.")

        contact = re.sub(r"[^\d+]", "", customer.get("phone") or "+919999999999")
        email = customer.get("email") or "customer@cravecloud.local"

        upi_res = _razorpay_request(
            "POST",
            "/payments/create/upi",
            {
                "amount": amount_paise,
                "currency": "INR",
                "order_id": rzp_order_id,
                "email": email,
                "contact": contact,
                "method": "upi",
                "upi": {
                    "flow": "collect",
                    "vpa": clean_vpa,
                },
                "description": f"CraveCloud Order {order['order_id']}",
            },
        )

        gateway_payment_id = upi_res.get("razorpay_payment_id") or upi_res.get("id")
        settlement = order.get("settlement") or calculate_settlement_split(
            order.get("subtotal"),
            order.get("delivery_fee"),
            order.get("tax_amount"),
            order.get("total_amount"),
        )
        settlement["settlement_status"] = "AWAITING_UPI_APPROVAL"

        updated = _update_order_payment_fields(
            order["order_id"],
            {
                "payment_method": "UPI",
                "payment_status": "AWAITING_UPI_APPROVAL",
                "payment_gateway": "razorpay",
                "gateway_order_id": rzp_order_id,
                "gateway_payment_id": gateway_payment_id,
                "upi_vpa_masked": mask_upi_vpa(clean_vpa),
                "payment_initiated_at": _utc_now(),
                "settlement": settlement,
            },
        )

        return {
            "order": updated,
            "payment": {
                "gateway": "razorpay",
                "mode": _gateway_mode(),
                "key_id": key_id,
                "gateway_order_id": rzp_order_id,
                "gateway_payment_id": gateway_payment_id,
                "upi_vpa_masked": mask_upi_vpa(clean_vpa),
                "status": "AWAITING_UPI_APPROVAL",
                "expires_in_seconds": 300,
                "message": (
                    f"UPI collect request sent to {mask_upi_vpa(clean_vpa)}. "
                    "Open your UPI app (GPay / PhonePe / Paytm / BHIM) and approve the payment."
                ),
            },
        }

    @staticmethod
    def initiate_card_payment(order_id: str, customer: dict):
        order = PaymentService._ensure_payable_order(order_id, customer["user_id"])
        key_id, _ = _require_gateway_credentials()

        amount_paise = int(round(float(order["total_amount"]) * 100))
        if amount_paise < 100:
            raise BadRequestError("Minimum online payment amount is INR 1.00.")

        rzp_order_id = order.get("gateway_order_id")
        if not rzp_order_id:
            rzp_order = _razorpay_request(
                "POST",
                "/orders",
                {
                    "amount": amount_paise,
                    "currency": "INR",
                    "receipt": order["order_id"],
                    "notes": {
                        "order_id": order["order_id"],
                        "customer_id": customer["user_id"],
                    },
                },
            )
            rzp_order_id = rzp_order.get("id")
            if not rzp_order_id:
                raise ServiceUnavailableError("Payment gateway did not return an order reference.")

        updated = _update_order_payment_fields(
            order["order_id"],
            {
                "payment_method": "CARD",
                "payment_status": "PAYMENT_PENDING",
                "payment_gateway": "razorpay",
                "gateway_order_id": rzp_order_id,
                "payment_initiated_at": _utc_now(),
            },
        )

        return {
            "order": updated,
            "checkout": {
                "key_id": key_id,
                "gateway_order_id": rzp_order_id,
                "amount_paise": amount_paise,
                "currency": "INR",
                "merchant_name": current_app.config.get("PLATFORM_MERCHANT_NAME", "CraveCloud"),
                "description": f"Order {order['order_id']}",
                "prefill": {
                    "name": customer.get("name", ""),
                    "email": customer.get("email", ""),
                    "contact": customer.get("phone", ""),
                },
            },
        }

    @staticmethod
    def verify_signature(order_id: str, customer_id: str, razorpay_order_id: str, razorpay_payment_id: str, razorpay_signature: str):
        order = OrderRepository.get_by_id(order_id)
        if not order:
            raise NotFoundError(f"Order '{order_id}' not found")
        if order.get("customer_id") != customer_id:
            raise ForbiddenError("You do not have permission to verify this payment.")

        if order.get("gateway_order_id") and order["gateway_order_id"] != razorpay_order_id:
            raise BadRequestError("Payment order reference does not match this order.")

        _, key_secret = _require_gateway_credentials()
        expected = hmac.new(
            key_secret.encode("utf-8"),
            f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(expected, (razorpay_signature or "").strip()):
            raise BadRequestError("Invalid payment signature verification failed.")

        settlement = order.get("settlement") or calculate_settlement_split(
            order.get("subtotal"),
            order.get("delivery_fee"),
            order.get("tax_amount"),
            order.get("total_amount"),
        )
        settlement["settlement_status"] = "CAPTURED_IN_ESCROW"

        updated = _update_order_payment_fields(
            order_id,
            {
                "payment_status": "PAID",
                "gateway_order_id": razorpay_order_id,
                "gateway_payment_id": razorpay_payment_id,
                "paid_at": _utc_now(),
                "settlement": settlement,
            },
        )
        return updated

    @staticmethod
    def check_payment_status(order_id: str, current_user: dict):
        order = OrderRepository.get_by_id(order_id)
        if not order:
            raise NotFoundError(f"Order '{order_id}' not found")
        role = current_user.get("role")
        if role != "ADMIN" and order.get("customer_id") != current_user.get("user_id"):
            raise ForbiddenError("You do not have permission to check this payment.")

        gateway_payment_id = order.get("gateway_payment_id")
        if (
            gateway_payment_id
            and order.get("payment_status") in {"PAYMENT_PENDING", "AWAITING_UPI_APPROVAL"}
            and _is_gateway_configured()
        ):
            try:
                gw = _razorpay_request("GET", f"/payments/{gateway_payment_id}")
                gw_status = (gw.get("status") or "").lower()
                settlement = order.get("settlement") or calculate_settlement_split(
                    order.get("subtotal"),
                    order.get("delivery_fee"),
                    order.get("tax_amount"),
                    order.get("total_amount"),
                )
                if gw_status == "captured":
                    settlement["settlement_status"] = "CAPTURED_IN_ESCROW"
                    order = _update_order_payment_fields(
                        order_id,
                        {
                            "payment_status": "PAID",
                            "paid_at": _utc_now(),
                            "gateway_status": gw_status,
                            "settlement": settlement,
                        },
                    )
                elif gw_status == "failed":
                    settlement["settlement_status"] = "FAILED"
                    order = _update_order_payment_fields(
                        order_id,
                        {
                            "payment_status": "FAILED",
                            "gateway_status": gw_status,
                            "payment_failure_reason": gw.get("error_description") or "Payment declined or expired.",
                            "settlement": settlement,
                        },
                    )
                else:
                    order = _update_order_payment_fields(
                        order_id,
                        {"gateway_status": gw_status or "created"},
                    )
            except (ServiceUnavailableError, BadRequestError) as exc:
                logger.warning("Gateway status poll failed for %s: %s", order_id, exc)

        return {
            "order_id": order["order_id"],
            "payment_method": order.get("payment_method"),
            "payment_status": order.get("payment_status"),
            "gateway_payment_id": order.get("gateway_payment_id"),
            "upi_vpa_masked": order.get("upi_vpa_masked"),
            "paid_at": order.get("paid_at"),
            "payment_failure_reason": order.get("payment_failure_reason"),
            "settlement": order.get("settlement"),
        }

    @staticmethod
    def handle_razorpay_webhook(raw_body: bytes, signature_header: str):
        _, _, webhook_secret = _get_gateway_credentials()
        if not webhook_secret:
            raise ServiceUnavailableError("Webhook secret is not configured.")

        expected = hmac.new(
            webhook_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, (signature_header or "").strip()):
            raise BadRequestError("Invalid webhook signature.")

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BadRequestError("Invalid webhook JSON payload.") from exc
        if not isinstance(payload, dict):
            raise BadRequestError("Invalid webhook JSON payload.")
        event = payload.get("event", "")
        payment_entity = (
            payload.get("payload", {}).get("payment", {}).get("entity", {})
        )
        notes = payment_entity.get("notes") or {}
        order_id = notes.get("order_id")
        if not order_id:
            return {"handled": False, "reason": "No order_id in webhook notes"}

        order = OrderRepository.get_by_id(order_id)
        if not order:
            return {"handled": False, "reason": f"Order {order_id} not found"}

        settlement = order.get("settlement") or calculate_settlement_split(
            order.get("subtotal"),
            order.get("delivery_fee"),
            order.get("tax_amount"),
            order.get("total_amount"),
        )
        if event == "payment.captured" and order.get("payment_status") != "PAID":
            settlement["settlement_status"] = "CAPTURED_IN_ESCROW"
            _update_order_payment_fields(
                order_id,
                {
                    "payment_status": "PAID",
                    "gateway_payment_id": payment_entity.get("id"),
                    "gateway_status": "captured",
                    "paid_at": _utc_now(),
                    "settlement": settlement,
                },
            )
            return {"handled": True, "order_id": order_id, "payment_status": "PAID"}

        if event == "payment.failed" and order.get("payment_status") != "PAID":
            settlement["settlement_status"] = "FAILED"
            _update_order_payment_fields(
                order_id,
                {
                    "payment_status": "FAILED",
                    "gateway_payment_id": payment_entity.get("id"),
                    "gateway_status": "failed",
                    "payment_failure_reason": payment_entity.get("error_description")
                    or "Payment failed.",
                    "settlement": settlement,
                },
            )
            return {"handled": True, "order_id": order_id, "payment_status": "FAILED"}

        return {"handled": False, "event": event}
