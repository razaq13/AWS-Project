import pytest
from app.repositories.delivery_repository import DeliveryRepository
from app.utils.exceptions import ConflictError
from tests.conftest import get_auth_headers


def _register_second_delivery_partner(client, email="priya.courier@demo.local"):
    res = client.post(
        "/api/auth/register/delivery",
        json={
            "name": "Priya Nair",
            "email": email,
            "phone": "+91 9811122334",
            "password": "Password123!",
            "confirm_password": "Password123!",
            "address": "Koramangala 4th Block, Bengaluru",
        },
    )
    assert res.status_code == 201
    return get_auth_headers(client, email, "Password123!")


def _create_ready_order(client, customer_headers, restaurant_headers):
    order_res = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "restaurant_id": "rest-001",
            "delivery_address": "88 Residency Flat 4B, Indiranagar, Bengaluru",
            "payment_method": "COD",
            "items": [{"menu_id": "menu-001", "quantity": 1}],
        },
    )
    assert order_res.status_code == 201
    order_id = order_res.get_json()["data"]["order"]["order_id"]

    for next_status in ("ACCEPTED", "PREPARING", "READY_FOR_PICKUP"):
        step = client.put(
            f"/api/orders/{order_id}/status",
            headers=restaurant_headers,
            json={"status": next_status},
        )
        assert step.status_code == 200
    return order_id


def test_delivery_dashboard_and_role_protection(client):
    partner_headers = get_auth_headers(client, "rohan.courier@demo.local")
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")
    restaurant_headers = get_auth_headers(client, "meera.kitchen@demo.local")

    # Non-delivery users and unauthenticated requests are rejected
    assert client.get("/api/delivery/dashboard").status_code == 401
    assert client.get("/api/delivery/dashboard", headers=customer_headers).status_code == 403
    assert client.get("/api/delivery/dashboard", headers=restaurant_headers).status_code == 403
    assert client.get("/api/delivery/available", headers=customer_headers).status_code == 403
    assert client.post("/api/delivery/ORD-1041/accept", headers=restaurant_headers).status_code == 403

    dash_res = client.get("/api/delivery/dashboard", headers=partner_headers)
    assert dash_res.status_code == 200
    data = dash_res.get_json()["data"]
    assert data["profile"]["role"] == "DELIVERY_PARTNER"
    assert data["stats"]["available_count"] >= 1
    assert data["stats"]["active_count"] == 0
    assert data["stats"]["completed_count"] == 0


def test_available_deliveries_hides_customer_pii_before_assignment(client):
    partner_headers = get_auth_headers(client, "rohan.courier@demo.local")

    avail_res = client.get("/api/delivery/available", headers=partner_headers)
    assert avail_res.status_code == 200
    deliveries = avail_res.get_json()["data"]["deliveries"]
    ord_1041 = next((d for d in deliveries if d["order_id"] == "ORD-1041"), None)
    assert ord_1041 is not None
    assert ord_1041["delivery_status"] == "AVAILABLE"
    assert ord_1041["restaurant_name"] == "Saffron Spice Kitchen"
    assert ord_1041["pickup_address"]
    # Customer PII must NOT be exposed prior to accepting the assignment
    assert "customer_name" not in ord_1041
    assert "customer_phone" not in ord_1041
    assert "customer_id" not in ord_1041
    assert "402, Lotus Residency" not in ord_1041.get("delivery_area", "")

    # Pre-assignment details preview also hides PII
    preview_res = client.get("/api/delivery/ORD-1041", headers=partner_headers)
    assert preview_res.status_code == 200
    preview = preview_res.get_json()["data"]["delivery"]
    assert "customer_name" not in preview
    assert "customer_phone" not in preview


def test_accept_delivery_conflict_and_concurrent_assignment_safety(app, client):
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")
    restaurant_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    rohan_headers = get_auth_headers(client, "rohan.courier@demo.local")
    priya_headers = _register_second_delivery_partner(client)

    order_id = _create_ready_order(client, customer_headers, restaurant_headers)

    # First partner accepts successfully
    first_try = client.post(f"/api/delivery/{order_id}/accept", headers=rohan_headers)
    assert first_try.status_code == 201

    # Simulate an interleaved concurrent request that read the order before commit
    # and now attempts the conditional DynamoDB transaction directly
    with app.app_context():
        with pytest.raises(ConflictError):
            DeliveryRepository.assign_delivery_and_update_order(
                delivery_record={
                    "delivery_id": "DEL-RACE01",
                    "order_id": order_id,
                    "delivery_partner_id": "deliv-race-002",
                    "pickup_status": "PENDING",
                    "delivery_status": "ASSIGNED",
                    "pickup_address": "18 Residency Rd",
                    "delivery_address": "88 Residency Flat 4B",
                    "assigned_at": "2026-12-10T10:00:00Z",
                    "status_history": [],
                },
                order_id=order_id,
                partner_id="deliv-race-002",
                now="2026-12-10T10:00:00Z",
            )

    # Subsequent HTTP attempt by second delivery partner returns 409 Conflict
    second_try = client.post(f"/api/delivery/{order_id}/accept", headers=priya_headers)
    assert second_try.status_code == 409

    # Order is no longer listed in available pool
    avail = client.get("/api/delivery/available", headers=priya_headers).get_json()["data"]["deliveries"]
    assert all(d["order_id"] != order_id for d in avail)


def test_ownership_status_transitions_history_and_visibility(client):
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")
    restaurant_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    rohan_headers = get_auth_headers(client, "rohan.courier@demo.local")
    priya_headers = _register_second_delivery_partner(client, "priya2.courier@demo.local")

    # Accept seeded ORD-1041 as Rohan
    accept_res = client.post("/api/delivery/ORD-1041/accept", headers=rohan_headers)
    assert accept_res.status_code == 201
    delivery = accept_res.get_json()["data"]["delivery"]
    assert delivery["delivery_status"] == "ASSIGNED"
    assert delivery["customer_name"] == "Aarav Sharma"
    assert delivery["delivery_address"]

    # Another delivery partner (Priya) cannot view or update Rohan's delivery
    assert client.get("/api/delivery/ORD-1041", headers=priya_headers).status_code == 403
    assert (
        client.patch(
            "/api/delivery/ORD-1041/status",
            headers=priya_headers,
            json={"status": "PICKED_UP"},
        ).status_code
        == 403
    )

    # Customer & Restaurant immediately see partner assignment on order
    cust_assigned = client.get("/api/orders/ORD-1041", headers=customer_headers).get_json()["data"]["order"]
    assert cust_assigned["delivery_assigned"] is True
    assert cust_assigned["delivery_status"] == "ASSIGNED"
    assert cust_assigned["delivery_partner_name"] == "Rohan Verma"
    assert "delivery_partner_email" not in cust_assigned
    assert "delivery_partner_phone" not in cust_assigned

    rest_orders = client.get("/api/restaurant/orders", headers=restaurant_headers).get_json()["data"]["orders"]
    rest_ord = next(o for o in rest_orders if o["order_id"] == "ORD-1041")
    assert rest_ord["delivery_assigned"] is True
    assert rest_ord["delivery_partner_name"] == "Rohan Verma"

    # Invalid skip transitions must fail with 409 Conflict
    skip_delivered = client.patch(
        "/api/delivery/ORD-1041/status",
        headers=rohan_headers,
        json={"status": "DELIVERED"},
    )
    assert skip_delivered.status_code == 409

    # Valid workflow: ASSIGNED -> PICKED_UP -> IN_TRANSIT -> DELIVERED
    pickup_res = client.patch(
        "/api/delivery/ORD-1041/status",
        headers=rohan_headers,
        json={"status": "PICKED_UP"},
    )
    assert pickup_res.status_code == 200
    assert pickup_res.get_json()["data"]["delivery"]["delivery_status"] == "PICKED_UP"
    assert pickup_res.get_json()["data"]["delivery"]["picked_up_at"]

    # Skip directly from PICKED_UP to DELIVERED without IN_TRANSIT/OUT_FOR_DELIVERY is rejected
    assert (
        client.patch(
            "/api/delivery/ORD-1041/status",
            headers=rohan_headers,
            json={"status": "DELIVERED"},
        ).status_code
        == 409
    )

    transit_res = client.patch(
        "/api/delivery/ORD-1041/status",
        headers=rohan_headers,
        json={"status": "IN_TRANSIT"},
    )
    assert transit_res.status_code == 200
    assert transit_res.get_json()["data"]["delivery"]["delivery_status"] == "IN_TRANSIT"
    assert transit_res.get_json()["data"]["delivery"]["in_transit_at"]

    delivered_res = client.patch(
        "/api/delivery/ORD-1041/status",
        headers=rohan_headers,
        json={"status": "DELIVERED"},
    )
    assert delivered_res.status_code == 200
    final_del = delivered_res.get_json()["data"]["delivery"]
    assert final_del["delivery_status"] == "DELIVERED"
    assert final_del["delivered_at"]
    assert len(final_del["status_history"]) == 4

    # Backward transition after DELIVERED fails
    assert (
        client.patch(
            "/api/delivery/ORD-1041/status",
            headers=rohan_headers,
            json={"status": "PICKED_UP"},
        ).status_code
        == 409
    )

    # Customer & Restaurant both see DELIVERED + PAID status
    cust_final = client.get("/api/orders/ORD-1041", headers=customer_headers).get_json()["data"]["order"]
    assert cust_final["order_status"] == "DELIVERED"
    assert cust_final["delivery_status"] == "DELIVERED"
    assert cust_final["payment_status"] == "PAID"

    rest_final_list = client.get("/api/restaurant/orders", headers=restaurant_headers).get_json()["data"]["orders"]
    rest_final = next(o for o in rest_final_list if o["order_id"] == "ORD-1041")
    assert rest_final["order_status"] == "DELIVERED"
    assert rest_final["delivery_status"] == "DELIVERED"

    # Completed delivery is preserved in partner's delivery history
    history_res = client.get(
        "/api/delivery/my-deliveries?status=COMPLETED",
        headers=rohan_headers,
    )
    assert history_res.status_code == 200
    hist_items = history_res.get_json()["data"]["deliveries"]
    assert len(hist_items) == 1
    assert hist_items[0]["order_id"] == "ORD-1041"
    assert hist_items[0]["delivery_status"] == "DELIVERED"
