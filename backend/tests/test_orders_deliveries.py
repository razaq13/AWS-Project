from tests.conftest import get_auth_headers


def test_create_order_computes_server_total_and_transitions(client):
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")
    restaurant_headers = get_auth_headers(client, "meera.kitchen@demo.local")

    res = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "restaurant_id": "rest-001",
            "delivery_address": "402 Lotus Residency, Bengaluru",
            "payment_method": "COD",
            "items": [
                {"menu_id": "menu-001", "quantity": 2},
                {"menu_id": "menu-002", "quantity": 1},
            ],
        },
    )
    assert res.status_code == 201
    order = res.get_json()["data"]["order"]
    assert order["subtotal"] == 920.0
    assert order["total_amount"] == 955.0
    assert order["order_status"] == "PENDING"

    order_id = order["order_id"]

    # Invalid skip transition PENDING -> DELIVERED should fail with 403/409
    bad_transition = client.put(
        f"/api/orders/{order_id}/status",
        headers=restaurant_headers,
        json={"status": "DELIVERED"},
    )
    assert bad_transition.status_code == 403
    assert bad_transition.get_json()["success"] is False

    # Valid transition sequence: PLACED -> ACCEPTED -> PREPARING -> READY_FOR_PICKUP
    for next_status in ("ACCEPTED", "PREPARING", "READY_FOR_PICKUP"):
        step = client.put(
            f"/api/orders/{order_id}/status",
            headers=restaurant_headers,
            json={"status": next_status},
        )
        assert step.status_code == 200
        assert step.get_json()["data"]["order"]["order_status"] == next_status


def test_order_validation_and_unavailable_item(client):
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")
    restaurant_headers = get_auth_headers(client, "meera.kitchen@demo.local")

    bad_qty = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "restaurant_id": "rest-001",
            "delivery_address": "402 Lotus Residency",
            "items": [{"menu_id": "menu-001", "quantity": 0}],
        },
    )
    assert bad_qty.status_code == 422

    # Mark menu-002 unavailable, then attempt order
    client.put(
        "/api/menu/menu-002",
        headers=restaurant_headers,
        json={"availability": False},
    )
    unavail = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "restaurant_id": "rest-001",
            "delivery_address": "402 Lotus Residency",
            "items": [{"menu_id": "menu-002", "quantity": 1}],
        },
    )
    assert unavail.status_code == 409


def test_delivery_assignment_and_status_sync(client):
    partner_headers = get_auth_headers(client, "rohan.courier@demo.local")
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")

    # ORD-1041 in seed data is READY_FOR_PICKUP
    assign_res = client.post(
        "/api/deliveries/assign",
        headers=partner_headers,
        json={"order_id": "ORD-1041"},
    )
    assert assign_res.status_code == 201
    delivery = assign_res.get_json()["data"]["delivery"]
    delivery_id = delivery["delivery_id"]
    assert delivery["delivery_status"] == "ASSIGNED"

    # Duplicate assignment must fail with 409
    dup_res = client.post(
        "/api/deliveries/assign",
        headers=partner_headers,
        json={"order_id": "ORD-1041"},
    )
    assert dup_res.status_code == 409

    for status in ("PICKED_UP", "OUT_FOR_DELIVERY", "DELIVERED"):
        upd = client.put(
            f"/api/deliveries/{delivery_id}/status",
            headers=partner_headers,
            json={"status": status},
        )
        assert upd.status_code == 200
        assert upd.get_json()["data"]["delivery"]["delivery_status"] == status

    # Verify order status & COD payment synced to DELIVERED / PAID
    order_res = client.get("/api/orders/ORD-1041", headers=customer_headers)
    order = order_res.get_json()["data"]["order"]
    assert order["order_status"] == "DELIVERED"
    assert order["payment_status"] == "PAID"


def test_delivery_invalid_inputs(client):
    partner_headers = get_auth_headers(client, "rohan.courier@demo.local")
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")

    missing_order = client.post(
        "/api/deliveries/assign",
        headers=partner_headers,
        json={"order_id": "ORD-9999"},
    )
    assert missing_order.status_code == 404

    wrong_role = client.post(
        "/api/deliveries/assign",
        headers=customer_headers,
        json={"order_id": "ORD-1041"},
    )
    assert wrong_role.status_code == 403
