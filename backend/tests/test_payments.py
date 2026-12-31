import hashlib
import hmac
import json
from app.services.payment_service import (
    calculate_settlement_split,
    mask_upi_vpa,
    validate_upi_vpa,
)
from app.utils.exceptions import ValidationError
import pytest
from tests.conftest import get_auth_headers


def test_upi_vpa_validation_and_masking():
    assert validate_upi_vpa("Rahul.Sharma@OKAxis") == "rahul.sharma@okaxis"
    assert validate_upi_vpa("9876543210@ybl") == "9876543210@ybl"
    assert mask_upi_vpa("9876543210@ybl").endswith("@ybl")
    assert "*" in mask_upi_vpa("9876543210@ybl")

    for bad in ("not-a-upi", "@okaxis", "abc@", "a@b", "spaces here@ybl"):
        with pytest.raises(ValidationError):
            validate_upi_vpa(bad)


def test_settlement_split_calculation(app):
    with app.app_context():
        split = calculate_settlement_split(
            subtotal=400.0, delivery_fee=35.0, tax_amount=20.0, total_amount=455.0
        )
        assert split["destination_account"] == "PAYMENT_GATEWAY_ESCROW"
        assert split["platform_commission"] == 60.0
        assert split["restaurant_payout"] == 340.0
        assert split["delivery_partner_payout"] == 35.0
        assert split["gross_amount"] == 455.0


def test_demo_payment_methods_rejected_and_upi_starts_pending(client):
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")

    bad_res = client.post(
        "/api/orders",
        headers=cust_headers,
        json={
            "restaurant_id": "rest-002",
            "delivery_address": "402 Lotus Residency, Bengaluru",
            "payment_method": "DEMO_UPI",
            "items": [{"menu_id": "menu-005", "quantity": 1}],
        },
    )
    assert bad_res.status_code in (400, 422)

    ok_res = client.post(
        "/api/orders",
        headers=cust_headers,
        json={
            "restaurant_id": "rest-002",
            "delivery_address": "402 Lotus Residency, Bengaluru",
            "payment_method": "UPI",
            "upi_id": "aarav@okaxis",
            "items": [{"menu_id": "menu-005", "quantity": 1}],
        },
    )
    assert ok_res.status_code == 201
    order = ok_res.get_json()["data"]["order"]
    assert order["payment_status"] == "PAYMENT_PENDING"
    assert order["settlement"]["destination_account"] == "PAYMENT_GATEWAY_ESCROW"
    assert "upi_vpa_masked" in order


def test_upi_collect_returns_503_when_gateway_unconfigured(client, monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "")

    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")
    create_res = client.post(
        "/api/orders",
        headers=cust_headers,
        json={
            "restaurant_id": "rest-002",
            "delivery_address": "402 Lotus Residency, Bengaluru",
            "payment_method": "UPI",
            "upi_id": "aarav@okaxis",
            "items": [{"menu_id": "menu-005", "quantity": 1}],
        },
    )
    order_id = create_res.get_json()["data"]["order"]["order_id"]

    res = client.post(
        "/api/payments/upi/collect",
        headers=cust_headers,
        json={"order_id": order_id, "upi_id": "aarav@okaxis"},
    )
    assert res.status_code == 503
    assert "RAZORPAY_KEY_ID" in res.get_json()["message"]


def test_razorpay_signature_verification_accepts_valid_and_rejects_bad(client, app, monkeypatch):
    app.config["RAZORPAY_KEY_ID"] = "rzp_test_unit123"
    app.config["RAZORPAY_KEY_SECRET"] = "secret_unit_xyz"
    secret = "secret_unit_xyz"

    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")
    create_res = client.post(
        "/api/orders",
        headers=cust_headers,
        json={
            "restaurant_id": "rest-002",
            "delivery_address": "402 Lotus Residency, Bengaluru",
            "payment_method": "CARD",
            "items": [{"menu_id": "menu-005", "quantity": 1}],
        },
    )
    order_id = create_res.get_json()["data"]["order"]["order_id"]

    # Inject config on app fixture created inside request via monkeypatch on BaseConfig
    from app.config import BaseConfig
    monkeypatch.setattr(BaseConfig, "RAZORPAY_KEY_ID", "rzp_test_unit123")
    monkeypatch.setattr(BaseConfig, "RAZORPAY_KEY_SECRET", secret)

    bad_verify = client.post(
        "/api/payments/verify",
        headers=cust_headers,
        json={
            "order_id": order_id,
            "razorpay_order_id": "order_Rzp001",
            "razorpay_payment_id": "pay_Rzp001",
            "razorpay_signature": "bad_sig",
        },
    )
    assert bad_verify.status_code == 400

    valid_sig = hmac.new(
        secret.encode("utf-8"),
        b"order_Rzp001|pay_Rzp001",
        hashlib.sha256,
    ).hexdigest()

    good_verify = client.post(
        "/api/payments/verify",
        headers=cust_headers,
        json={
            "order_id": order_id,
            "razorpay_order_id": "order_Rzp001",
            "razorpay_payment_id": "pay_Rzp001",
            "razorpay_signature": valid_sig,
        },
    )
    assert good_verify.status_code == 200
    updated = good_verify.get_json()["data"]["order"]
    assert updated["payment_status"] == "PAID"
    assert updated["settlement"]["settlement_status"] == "CAPTURED_IN_ESCROW"
