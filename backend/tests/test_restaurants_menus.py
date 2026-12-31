from tests.conftest import get_auth_headers


def test_list_and_filter_restaurants(client):
    res = client.get("/api/restaurants")
    assert res.status_code == 200
    body = res.get_json()
    assert body["success"] is True
    assert body["data"]["count"] >= 2

    filtered = client.get("/api/restaurants?cuisine=Pizza")
    assert filtered.status_code == 200
    assert filtered.get_json()["data"]["count"] == 1


def test_restaurant_single_profile_rule_crud_and_status(client):
    # Meera already owns rest-001; creating a second restaurant must fail with 409
    meera_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    dup_rest = client.post(
        "/api/restaurants",
        headers=meera_headers,
        json={
            "restaurant_name": "Second Kitchen",
            "description": "Trying to bypass one restaurant per owner.",
            "address": "12 MG Road, Bengaluru",
            "cuisine": "Pizza",
        },
    )
    assert dup_rest.status_code == 409

    # Update Meera's existing restaurant profile & opening status
    upd_res = client.put(
        "/api/restaurants/rest-001",
        headers=meera_headers,
        json={
            "restaurant_name": "Saffron Spice Kitchen Deluxe",
            "contact_number": "+91 98201 99999",
        },
    )
    assert upd_res.status_code == 200
    assert upd_res.get_json()["data"]["restaurant"]["restaurant_name"] == "Saffron Spice Kitchen Deluxe"

    status_res = client.patch(
        "/api/restaurants/rest-001/status",
        headers=meera_headers,
        json={"is_open": False},
    )
    assert status_res.status_code == 200
    assert status_res.get_json()["data"]["restaurant"]["is_open"] is False

    # Cross-owner status toggle must be forbidden (403)
    marco_headers = get_auth_headers(client, "marco.bistro@demo.local")
    cross_status = client.patch(
        "/api/restaurants/rest-001/status",
        headers=marco_headers,
        json={"is_open": True},
    )
    assert cross_status.status_code == 403

    # Missing restaurant returns 404
    assert client.get("/api/restaurants/rest-nonexistent").status_code == 404


def test_restaurant_validation_error(client):
    meera_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    res = client.put(
        "/api/restaurants/rest-001",
        headers=meera_headers,
        json={"image_url": "not-a-valid-url"},
    )
    assert res.status_code == 422
    body = res.get_json()
    assert body["success"] is False
    assert "errors" in body


def test_menu_crud_availability_and_customer_blocking(client):
    meera_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    marco_headers = get_auth_headers(client, "marco.bistro@demo.local")
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")

    # Add valid food item
    create_res = client.post(
        "/api/restaurants/rest-001/menu",
        headers=meera_headers,
        json={
            "food_name": "Mutton Rogan Josh",
            "description": "Slow braised Kashmiri lamb curry.",
            "category": "North Indian",
            "price": 395,
            "image_url": "https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=700&q=80",
            "availability_status": "AVAILABLE",
        },
    )
    assert create_res.status_code == 201
    menu_id = create_res.get_json()["data"]["menu_item"]["menu_id"]

    # Retrieve single item
    get_one = client.get(f"/api/menu/{menu_id}")
    assert get_one.status_code == 200
    assert get_one.get_json()["data"]["menu_item"]["food_name"] == "Mutton Rogan Josh"

    # Invalid price / category / URL rejected (422)
    assert (
        client.post(
            "/api/restaurants/rest-001/menu",
            headers=meera_headers,
            json={"food_name": "Bad Price", "category": "Biryani", "price": -5},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/restaurants/rest-001/menu",
            headers=meera_headers,
            json={"food_name": "Bad URL", "category": "Biryani", "price": 150, "image_url": "ftp://bad"},
        ).status_code
        == 422
    )

    # Mark OUT_OF_STOCK via PATCH /api/menu/<id>/availability
    avail_res = client.patch(
        f"/api/menu/{menu_id}/availability",
        headers=meera_headers,
        json={"availability_status": "OUT_OF_STOCK"},
    )
    assert avail_res.status_code == 200
    assert avail_res.get_json()["data"]["menu_item"]["availability"] is False
    assert avail_res.get_json()["data"]["menu_item"]["availability_status"] == "OUT_OF_STOCK"

    # Customer available_only=true menu hides OUT_OF_STOCK item
    cust_menu = client.get("/api/restaurants/rest-001/menu?available_only=true")
    cust_menu_ids = {i["menu_id"] for i in cust_menu.get_json()["data"]["menu"]}
    assert menu_id not in cust_menu_ids

    # Customer cannot order OUT_OF_STOCK item (409)
    order_blocked = client.post(
        "/api/orders",
        headers=cust_headers,
        json={
            "restaurant_id": "rest-001",
            "delivery_address": "402 Lotus Residency, Bengaluru",
            "items": [{"menu_id": menu_id, "quantity": 1}],
        },
    )
    assert order_blocked.status_code == 409

    # Cross-restaurant modification must fail (403)
    assert (
        client.patch(
            f"/api/menu/{menu_id}/availability",
            headers=marco_headers,
            json={"availability_status": "AVAILABLE"},
        ).status_code
        == 403
    )

    # Edit & Delete own item
    upd = client.put(f"/api/menu/{menu_id}", headers=meera_headers, json={"price": 425})
    assert upd.status_code == 200
    assert upd.get_json()["data"]["menu_item"]["price"] == 425.0

    delete_res = client.delete(f"/api/menu/{menu_id}", headers=meera_headers)
    assert delete_res.status_code == 200
    assert client.get(f"/api/menu/{menu_id}").status_code == 404


def test_owner_dashboard_menu_and_orders_endpoints(client):
    meera_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")

    # Unauthenticated or customer blocked
    assert client.get("/api/restaurant/dashboard").status_code == 401
    assert client.get("/api/restaurant/dashboard", headers=cust_headers).status_code == 403

    dash = client.get("/api/restaurant/dashboard", headers=meera_headers)
    assert dash.status_code == 200
    dash_data = dash.get_json()["data"]
    assert dash_data["restaurant"]["restaurant_id"] == "rest-001"
    assert dash_data["stats"]["total_menu_items"] >= 2
    assert dash_data["stats"]["total_orders"] >= 1

    owner_menu = client.get("/api/restaurant/menu", headers=meera_headers)
    assert owner_menu.status_code == 200
    assert owner_menu.get_json()["data"]["count"] >= 2

    owner_orders = client.get("/api/restaurant/orders", headers=meera_headers)
    assert owner_orders.status_code == 200
    assert owner_orders.get_json()["data"]["count"] >= 1
