from tests.conftest import get_auth_headers


def test_cart_add_update_remove_and_clear(client):
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")

    # Initially empty
    empty = client.get("/api/cart", headers=cust_headers)
    assert empty.status_code == 200
    assert empty.get_json()["data"]["cart"]["items"] == []

    # 1. Add item to cart
    add1 = client.post(
        "/api/cart/items",
        headers=cust_headers,
        json={"restaurant_id": "rest-001", "menu_id": "menu-001", "quantity": 2},
    )
    assert add1.status_code == 201
    cart = add1.get_json()["data"]["cart"]
    assert cart["item_count"] == 2
    assert cart["subtotal"] == 640.0

    # Add second item from same restaurant
    add2 = client.post(
        "/api/cart/items",
        headers=cust_headers,
        json={"menu_id": "menu-002", "quantity": 1},
    )
    assert add2.status_code == 201
    assert add2.get_json()["data"]["cart"]["subtotal"] == 920.0

    # 2. Update quantity
    upd = client.put(
        "/api/cart/items/menu-001",
        headers=cust_headers,
        json={"quantity": 3},
    )
    assert upd.status_code == 200
    assert upd.get_json()["data"]["cart"]["subtotal"] == 1240.0

    # 3. Remove one item
    rem = client.delete("/api/cart/items/menu-002", headers=cust_headers)
    assert rem.status_code == 200
    assert rem.get_json()["data"]["cart"]["item_count"] == 3

    # 4. Clear cart
    clr = client.delete("/api/cart", headers=cust_headers)
    assert clr.status_code == 200
    assert clr.get_json()["data"]["cart"]["items"] == []


def test_cart_rejects_unavailable_invalid_qty_and_cross_restaurant(client):
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")
    rest_headers = get_auth_headers(client, "meera.kitchen@demo.local")

    # 5. Reject unavailable item
    client.patch(
        "/api/menu/menu-002/availability",
        headers=rest_headers,
        json={"availability_status": "OUT_OF_STOCK"},
    )
    unavail = client.post(
        "/api/cart/items",
        headers=cust_headers,
        json={"menu_id": "menu-002", "quantity": 1},
    )
    assert unavail.status_code == 409

    # 6. Reject invalid quantities (0, negative, float, >50)
    for bad_qty in (0, -2, 1.5, 51, "2"):
        bad = client.post(
            "/api/cart/items",
            headers=cust_headers,
            json={"menu_id": "menu-001", "quantity": bad_qty},
        )
        assert bad.status_code == 422

    # 7. Prevent mixing items from multiple restaurants in one cart
    assert (
        client.post(
            "/api/cart/items",
            headers=cust_headers,
            json={"menu_id": "menu-001", "quantity": 1},
        ).status_code
        == 201
    )
    cross_rest = client.post(
        "/api/cart/items",
        headers=cust_headers,
        json={"menu_id": "menu-005", "quantity": 1},
    )
    assert cross_rest.status_code == 409


def test_checkout_preview_and_order_placement_with_idempotency(app, client):
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")

    # 10. Reject empty cart checkout preview & order placement
    assert (
        client.post("/api/checkout/preview", headers=cust_headers, json={}).status_code
        == 400
    )
    assert client.post("/api/orders", headers=cust_headers, json={}).status_code == 400

    # Add items & configure tax rate to verify server total calculation
    client.post(
        "/api/cart/items",
        headers=cust_headers,
        json={"menu_id": "menu-001", "quantity": 2},
    )
    app.config["DEFAULT_TAX_RATE"] = 0.05

    # 8. Checkout preview calculates totals strictly on server
    preview_res = client.post(
        "/api/checkout/preview",
        headers=cust_headers,
        json={"delivery_address": "99 Indiranagar, Bengaluru"},
    )
    assert preview_res.status_code == 200
    checkout = preview_res.get_json()["data"]["checkout"]
    assert checkout["subtotal"] == 640.0
    assert checkout["delivery_fee"] == 35.0
    assert checkout["tax_amount"] == 32.0
    assert checkout["total_amount"] == 707.0

    # 9 & 12. Place order with idempotency key; repeated call replays without duplicating
    idem_key = "checkout-idem-12345"
    order_res = client.post(
        "/api/orders",
        headers={**cust_headers, "Idempotency-Key": idem_key},
        json={
            "delivery_address": "99 Indiranagar, Bengaluru",
            "payment_method": "COD",
        },
    )
    assert order_res.status_code == 201
    order = order_res.get_json()["data"]["order"]
    assert order["order_status"] == "PENDING"
    assert order["total_amount"] == 707.0

    # 13. Cart is cleared after successful order creation
    cart_after = client.get("/api/cart", headers=cust_headers)
    assert cart_after.get_json()["data"]["cart"]["items"] == []

    # Retry with same idempotency key returns same order even though cart is now empty
    replay_res = client.post(
        "/api/orders",
        headers={**cust_headers, "Idempotency-Key": idem_key},
        json={"delivery_address": "99 Indiranagar, Bengaluru"},
    )
    assert replay_res.status_code == 200
    assert replay_res.get_json()["data"]["idempotent_replay"] is True
    assert replay_res.get_json()["data"]["order"]["order_id"] == order["order_id"]

    # Customer order history newest-first
    my_orders = client.get("/api/orders/my-orders", headers=cust_headers)
    assert my_orders.status_code == 200
    orders_list = my_orders.get_json()["data"]["orders"]
    assert orders_list[0]["order_id"] == order["order_id"]


def test_cart_not_cleared_on_failed_order_and_snapshot_preserved(client):
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")
    rest_headers = get_auth_headers(client, "meera.kitchen@demo.local")

    client.post(
        "/api/cart/items",
        headers=cust_headers,
        json={"menu_id": "menu-001", "quantity": 1},
    )

    # Mark item unavailable AFTER adding to cart -> order placement must fail AND keep cart intact
    client.patch(
        "/api/menu/menu-001/availability",
        headers=rest_headers,
        json={"availability_status": "UNAVAILABLE"},
    )
    failed_order = client.post(
        "/api/orders",
        headers=cust_headers,
        json={"delivery_address": "402 Lotus Residency, Bengaluru"},
    )
    assert failed_order.status_code == 409

    # 13. Cart must NOT be cleared when order fails
    cart_still_has_item = client.get("/api/cart", headers=cust_headers)
    assert cart_still_has_item.get_json()["data"]["cart"]["item_count"] == 1

    # Re-enable item, place order, then change menu price -> historical order snapshot preserved
    client.patch(
        "/api/menu/menu-001/availability",
        headers=rest_headers,
        json={"availability_status": "AVAILABLE"},
    )
    placed = client.post(
        "/api/orders",
        headers=cust_headers,
        json={"delivery_address": "402 Lotus Residency, Bengaluru"},
    )
    assert placed.status_code == 201
    order_id = placed.get_json()["data"]["order"]["order_id"]
    original_unit_price = placed.get_json()["data"]["order"]["items"][0]["unit_price"]
    assert original_unit_price == 320.0

    # Restaurant changes menu price to 999
    client.put("/api/menu/menu-001", headers=rest_headers, json={"price": 999.0})

    # 14. Historical order keeps original 320.0 snapshot
    fetched_order = client.get(f"/api/orders/{order_id}", headers=cust_headers)
    assert fetched_order.status_code == 200
    assert fetched_order.get_json()["data"]["order"]["items"][0]["unit_price"] == 320.0


def test_unauthorized_cart_checkout_and_order_access(client):
    # Unauthenticated -> 401
    assert client.get("/api/cart").status_code == 401
    assert client.post("/api/checkout/preview", json={}).status_code == 401
    assert client.get("/api/orders/my-orders").status_code == 401

    # Non-customer roles -> 403
    rest_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    deliv_headers = get_auth_headers(client, "rohan.courier@demo.local")
    for bad_headers in (rest_headers, deliv_headers):
        assert client.get("/api/cart", headers=bad_headers).status_code == 403
        assert (
            client.post("/api/checkout/preview", headers=bad_headers, json={}).status_code
            == 403
        )
        assert client.get("/api/orders/my-orders", headers=bad_headers).status_code == 403

    # Register second customer -> cannot access first customer's order (403)
    client.post(
        "/api/auth/register/customer",
        json={
            "name": "Other Customer",
            "email": "other.cust@example.com",
            "phone": "+91 98111 00001",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
            "address": "12 Park Road",
        },
    )
    other_headers = get_auth_headers(client, "other.cust@example.com", "StrongPass123")
    assert client.get("/api/orders/ORD-1041", headers=other_headers).status_code == 403
