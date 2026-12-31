import hashlib
import hmac
from unittest.mock import MagicMock, patch
from app.aws.dynamodb import check_dynamodb_connection
from app.repositories.order_repository import OrderRepository
from app.services.auth_service import AuthService
from tests.conftest import get_auth_headers


def test_readiness_check_uses_describe_table_not_list_tables(app):
    """Ensure readiness check aligns with least-privilege IAM (DescribeTable, not ListTables)."""
    mock_client = MagicMock()
    mock_client.describe_table.return_value = {"Table": {"TableStatus": "ACTIVE"}}
    with app.app_context():
        with patch("app.aws.dynamodb.get_dynamodb_client", return_value=mock_client):
            assert check_dynamodb_connection() is True
            mock_client.describe_table.assert_called_once_with(
                TableName=app.config["USERS_TABLE"]
            )
            mock_client.list_tables.assert_not_called()


def test_orders_endpoints_strip_customer_pii_for_unassigned_delivery_partner(client, app):
    """Delivery partners must not see customer name, phone, or full street address pre-assignment."""
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")
    rest_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    partner_headers = get_auth_headers(client, "rohan.courier@demo.local")

    order_res = client.post(
        "/api/orders",
        headers=cust_headers,
        json={
            "restaurant_id": "rest-001",
            "delivery_address": "Flat 99, Secret Villa, Indiranagar, Bengaluru",
            "payment_method": "COD",
            "items": [{"menu_id": "menu-001", "quantity": 1}],
        },
    )
    assert order_res.status_code == 201
    order_id = order_res.get_json()["data"]["order"]["order_id"]

    for next_status in ("ACCEPTED", "PREPARING", "READY_FOR_PICKUP"):
        r = client.put(
            f"/api/orders/{order_id}/status",
            headers=rest_headers,
            json={"status": next_status},
        )
        assert r.status_code == 200

    # List endpoint
    list_res = client.get("/api/orders?status=READY_FOR_PICKUP", headers=partner_headers)
    assert list_res.status_code == 200
    target = next(
        o for o in list_res.get_json()["data"]["orders"] if o["order_id"] == order_id
    )
    assert "customer_name" not in target
    assert "customer_phone" not in target
    assert "Flat 99" not in target["delivery_address"]
    assert "Secret Villa" not in target["delivery_address"]

    # Detail endpoint
    detail_res = client.get(f"/api/orders/{order_id}", headers=partner_headers)
    assert detail_res.status_code == 200
    detail = detail_res.get_json()["data"]["order"]
    assert "customer_name" not in detail
    assert "customer_phone" not in detail
    assert "Flat 99" not in detail["delivery_address"]

    # After accepting, partner SHOULD receive full delivery details
    accept_res = client.post(f"/api/delivery/{order_id}/accept", headers=partner_headers)
    assert accept_res.status_code == 201
    detail_after = client.get(f"/api/orders/{order_id}", headers=partner_headers).get_json()["data"]["order"]
    assert "Flat 99" in detail_after["delivery_address"]


def test_cancelling_paid_order_marks_refund_pending(client, app):
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")
    order_res = client.post(
        "/api/orders",
        headers=cust_headers,
        json={
            "restaurant_id": "rest-001",
            "delivery_address": "12 MG Road, Bengaluru",
            "payment_method": "CARD",
            "items": [{"menu_id": "menu-001", "quantity": 1}],
        },
    )
    assert order_res.status_code == 201
    order_id = order_res.get_json()["data"]["order"]["order_id"]

    with app.app_context():
        OrderRepository._table().update_item(
            Key={"order_id": order_id},
            UpdateExpression="SET payment_status = :paid",
            ExpressionAttributeValues={":paid": "PAID"},
        )

    cancel_res = client.put(
        f"/api/orders/{order_id}/status",
        headers=cust_headers,
        json={"status": "CANCELLED", "reason": "Changed mind"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.get_json()["data"]["order"]["payment_status"] == "REFUND_PENDING"


def test_razorpay_webhook_rejects_malformed_json_with_400(client, app):
    secret = "whsec_phase16_test"
    app.config["RAZORPAY_WEBHOOK_SECRET"] = secret

    raw_bad = b"{not-valid-json"
    sig = hmac.new(secret.encode("utf-8"), raw_bad, hashlib.sha256).hexdigest()

    res = client.post(
        "/api/payments/webhook/razorpay",
        data=raw_bad,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": sig,
        },
    )
    assert res.status_code == 400
    assert "Invalid webhook JSON" in res.get_json()["message"]


def test_invalid_limit_query_param_does_not_500(client):
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")
    rest_headers = get_auth_headers(client, "meera.kitchen@demo.local")

    for url, headers in (
        ("/api/orders?limit=abc", cust_headers),
        ("/api/orders/my-orders?limit=xyz", cust_headers),
        ("/api/restaurant/orders?limit=notanumber", rest_headers),
        ("/api/restaurant/menu?limit=foo", rest_headers),
    ):
        res = client.get(url, headers=headers)
        assert res.status_code == 200, f"Unexpected status {res.status_code} for {url}"


def test_full_phase16_four_role_api_e2e_reconciliation(client, app):
    """End-to-end API flow across Customer -> Restaurant -> Delivery -> Admin Analytics."""
    # 1. Admin provision
    with app.app_context():
        AuthService.provision_admin(
            name="QA Admin",
            email="qa.admin@cravecloud.local",
            phone="+91 98000 00016",
            password="QaAdminPass123!",
        )

    # 2. Customer registers and logs in
    reg = client.post(
        "/api/auth/register/customer",
        json={
            "name": "Priya QA",
            "email": "priya.qa@example.com",
            "phone": "+91 98765 00016",
            "address": "101 QA Street, Koramangala, Bengaluru",
            "password": "StrongPass123!",
            "confirm_password": "StrongPass123!",
        },
    )
    assert reg.status_code == 201
    cust_headers = get_auth_headers(client, "priya.qa@example.com", "StrongPass123!")

    # 3. Browse & Cart add/update/remove
    assert client.get("/api/restaurants").status_code == 200
    assert (
        client.post(
            "/api/cart/items",
            headers=cust_headers,
            json={"restaurant_id": "rest-001", "menu_id": "menu-001", "quantity": 1},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/cart/items",
            headers=cust_headers,
            json={"restaurant_id": "rest-001", "menu_id": "menu-002", "quantity": 1},
        ).status_code
        == 201
    )
    assert (
        client.put(
            "/api/cart/items/menu-001",
            headers=cust_headers,
            json={"quantity": 2},
        ).status_code
        == 200
    )
    assert client.delete("/api/cart/items/menu-002", headers=cust_headers).status_code == 200

    # Preview totals: 2 * 320 = 640 subtotal + 35 delivery = 675
    preview = client.post("/api/checkout/preview", headers=cust_headers, json={})
    assert preview.status_code == 200
    assert preview.get_json()["data"]["checkout"]["total_amount"] == 675.0

    # Place order with idempotency key (even if SNS raises, order succeeds)
    with patch("app.aws.sns_client.get_sns_client") as mock_sns:
        mock_sns.return_value.publish.side_effect = RuntimeError("SNS unavailable")
        with app.app_context():
            app.config["SNS_ENABLED"] = True
            app.config["SNS_TOPIC_ARN"] = "arn:aws:sns:ap-south-1:123456789012:qa"
        try:
            idem_headers = {**cust_headers, "Idempotency-Key": "qa-p16-order-1"}
            placed = client.post(
                "/api/orders",
                headers=idem_headers,
                json={"delivery_address": "101 QA Street, Koramangala, Bengaluru", "payment_method": "COD"},
            )
            assert placed.status_code == 201
            order = placed.get_json()["data"]["order"]
            order_id = order["order_id"]
            assert order["total_amount"] == 675.0

            replay = client.post(
                "/api/orders",
                headers=idem_headers,
                json={"delivery_address": "101 QA Street, Koramangala, Bengaluru", "payment_method": "COD"},
            )
            assert replay.status_code == 200
            assert replay.get_json()["data"]["idempotent_replay"] is True
            assert replay.get_json()["data"]["order"]["order_id"] == order_id
        finally:
            with app.app_context():
                app.config["SNS_ENABLED"] = False
                app.config["SNS_TOPIC_ARN"] = None

    # Cart cleared after checkout
    assert client.get("/api/cart", headers=cust_headers).get_json()["data"]["cart"]["items"] == []

    # 4. Restaurant processes order
    rest_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    for status in ("ACCEPTED", "PREPARING", "READY_FOR_PICKUP"):
        res = client.put(
            f"/api/orders/{order_id}/status",
            headers=rest_headers,
            json={"status": status},
        )
        assert res.status_code == 200

    # 5. Delivery accepts & completes (double-claim returns 409)
    partner_headers = get_auth_headers(client, "rohan.courier@demo.local")
    assert client.post(f"/api/delivery/{order_id}/accept", headers=partner_headers).status_code == 201
    assert client.post(f"/api/delivery/{order_id}/accept", headers=partner_headers).status_code == 409
    for d_status in ("PICKED_UP", "IN_TRANSIT", "DELIVERED"):
        res = client.patch(
            f"/api/delivery/{order_id}/status",
            headers=partner_headers,
            json={"status": d_status},
        )
        assert res.status_code == 200

    # 6. Admin verifies order & analytics totals
    admin_headers = get_auth_headers(client, "qa.admin@cravecloud.local", "QaAdminPass123!")
    admin_order = client.get(f"/api/admin/orders/{order_id}", headers=admin_headers)
    assert admin_order.status_code == 200
    assert admin_order.get_json()["data"]["order"]["order_status"] == "DELIVERED"
    assert admin_order.get_json()["data"]["order"]["payment_status"] == "PAID"

    ov = client.get("/api/admin/analytics/overview?range=today", headers=admin_headers)
    assert ov.status_code == 200
    ov_data = ov.get_json()["data"]
    assert ov_data["total_orders"] == 1
    assert ov_data["completed_orders"] == 1
    assert ov_data["total_order_value"] == 675.0
    assert ov_data["delivered_order_value"] == 675.0
