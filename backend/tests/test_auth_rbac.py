from datetime import timedelta
from flask_jwt_extended import create_access_token
from tests.conftest import clear_client_cookies, get_auth_headers


def test_customer_registration_and_login(client):
    reg = client.post(
        "/api/auth/register/customer",
        json={
            "name": "Neha Kapoor",
            "email": "neha.kapoor@example.com",
            "phone": "+91 98111 22334",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
            "address": "22 Park Street, Kolkata",
        },
    )
    assert reg.status_code == 201
    user = reg.get_json()["data"]["user"]
    assert user["role"] == "CUSTOMER"
    assert "password_hash" not in user

    login_res = client.post(
        "/api/auth/login",
        json={"email": "neha.kapoor@example.com", "password": "StrongPass123"},
    )
    assert login_res.status_code == 200
    assert login_res.get_json()["data"]["user"]["email"] == "neha.kapoor@example.com"
    set_cookie_headers = login_res.headers.getlist("Set-Cookie")
    assert any("access_token_cookie=" in h and "HttpOnly" in h for h in set_cookie_headers)
    assert any("refresh_token_cookie=" in h and "HttpOnly" in h for h in set_cookie_headers)


def test_restaurant_and_delivery_registration(client):
    rest_reg = client.post(
        "/api/auth/register/restaurant",
        json={
            "owner_name": "Vikram Bedi",
            "restaurant_name": "Bedi Dhaba",
            "email": "vikram.dhaba@example.com",
            "phone": "+91 98222 33445",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
            "restaurant_address": "14 Sector 17, Chandigarh",
            "cuisine": "North Indian",
        },
    )
    assert rest_reg.status_code == 201
    data = rest_reg.get_json()["data"]
    assert data["user"]["role"] == "RESTAURANT"
    assert data["restaurant"]["owner_id"] == data["user"]["user_id"]

    deliv_reg = client.post(
        "/api/auth/register/delivery",
        json={
            "name": "Arjun Das",
            "email": "arjun.courier@example.com",
            "phone": "+91 98333 44556",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
            "address": "Salt Lake Sector V, Kolkata",
        },
    )
    assert deliv_reg.status_code == 201
    assert deliv_reg.get_json()["data"]["user"]["role"] == "DELIVERY_PARTNER"


def test_registration_validation_and_duplicate_email(client):
    dup = client.post(
        "/api/auth/register/customer",
        json={
            "name": "Duplicate User",
            "email": "aarav.customer@demo.local",
            "phone": "+91 98765 43210",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
            "address": "123 Main Street",
        },
    )
    assert dup.status_code == 409

    bad_email = client.post(
        "/api/auth/register/customer",
        json={
            "name": "Bad Email",
            "email": "not-an-email",
            "phone": "+91 98765 43210",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
            "address": "123 Main Street",
        },
    )
    assert bad_email.status_code == 422

    weak_pwd = client.post(
        "/api/auth/register/customer",
        json={
            "name": "Weak Password",
            "email": "weak@example.com",
            "phone": "+91 98765 43210",
            "password": "short",
            "confirm_password": "short",
            "address": "123 Main Street",
        },
    )
    assert weak_pwd.status_code == 422

    mismatch = client.post(
        "/api/auth/register/customer",
        json={
            "name": "Mismatch User",
            "email": "mismatch@example.com",
            "phone": "+91 98765 43210",
            "password": "StrongPass123",
            "confirm_password": "DifferentPass123",
            "address": "123 Main Street",
        },
    )
    assert mismatch.status_code == 422


def test_invalid_login_does_not_leak_email_existence(client):
    wrong_pwd = client.post(
        "/api/auth/login",
        json={"email": "aarav.customer@demo.local", "password": "WrongPassword9"},
    )
    missing_email = client.post(
        "/api/auth/login",
        json={"email": "nonexistent@example.com", "password": "WrongPassword9"},
    )
    assert wrong_pwd.status_code == 401
    assert missing_email.status_code == 401
    assert wrong_pwd.get_json()["message"] == missing_email.get_json()["message"]


def test_cookie_csrf_refresh_logout_and_revocation(client):
    login_res = client.post(
        "/api/auth/login",
        json={"email": "aarav.customer@demo.local", "password": "DemoPass123"},
    )
    assert login_res.status_code == 200

    # Cookie-authenticated GET /api/auth/me works automatically
    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.get_json()["data"]["user"]["email"] == "aarav.customer@demo.local"

    # Extract CSRF tokens from cookie jar for mutating cookie requests
    csrf_access = client.get_cookie("csrf_access_token").value
    csrf_refresh = client.get_cookie("csrf_refresh_token").value

    # Mutating cookie request WITHOUT CSRF token must fail (CSRF protection check)
    no_csrf_logout = client.post("/api/auth/logout")
    assert no_csrf_logout.status_code == 401

    # Refresh token flow with CSRF header
    refresh_res = client.post(
        "/api/auth/refresh",
        headers={"X-CSRF-TOKEN": csrf_refresh},
    )
    assert refresh_res.status_code == 200
    assert "access_token" in refresh_res.get_json()["data"]
    refreshed_csrf_access = client.get_cookie("csrf_access_token").value
    bearer_token = refresh_res.get_json()["data"]["access_token"]

    # Logout using cookie + CSRF token
    logout_res = client.post(
        "/api/auth/logout",
        headers={"X-CSRF-TOKEN": refreshed_csrf_access},
    )
    assert logout_res.status_code == 200

    # Revoked token is rejected even via Bearer header
    clear_client_cookies(client)
    revoked_check = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {bearer_token}"},
    )
    assert revoked_check.status_code == 401
    assert revoked_check.get_json()["code"] == "TOKEN_REVOKED"


def test_expired_token_rejected(app, client):
    with app.app_context():
        expired_token = create_access_token(
            identity="cust-demo-001",
            additional_claims={"role": "CUSTOMER"},
            expires_delta=timedelta(seconds=-5),
        )
    res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert res.status_code == 401
    assert res.get_json()["code"] == "TOKEN_EXPIRED"


def test_unauthenticated_and_role_restrictions(client):
    # Unauthenticated access to protected endpoints -> 401
    assert client.get("/api/orders").status_code == 401
    assert client.post("/api/restaurants", json={}).status_code == 401
    assert client.get("/api/deliveries").status_code == 401

    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")
    rest1_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    rest2_headers = get_auth_headers(client, "marco.bistro@demo.local")
    deliv_headers = get_auth_headers(client, "rohan.courier@demo.local")

    # Customer cannot create restaurant or menu item or assign delivery -> 403
    assert (
        client.post(
            "/api/restaurants",
            headers=cust_headers,
            json={
                "restaurant_name": "Hack Kitchen",
                "description": "Unauthorized",
                "address": "123 Street",
                "cuisine": "Pizza",
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/restaurants/rest-001/menu",
            headers=cust_headers,
            json={"food_name": "Hack Dish", "category": "Pizza", "price": 100},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/deliveries/assign",
            headers=cust_headers,
            json={"order_id": "ORD-1041"},
        ).status_code
        == 403
    )

    # Restaurant & Delivery cannot place orders -> 403
    order_payload = {
        "restaurant_id": "rest-001",
        "delivery_address": "123 Street",
        "items": [{"menu_id": "menu-001", "quantity": 1}],
    }
    assert client.post("/api/orders", headers=rest1_headers, json=order_payload).status_code == 403
    assert client.post("/api/orders", headers=deliv_headers, json=order_payload).status_code == 403

    # Cross-restaurant protection: rest2 (Marco) cannot modify rest1 (Meera)'s menu or orders
    assert (
        client.put(
            "/api/menu/menu-001",
            headers=rest2_headers,
            json={"price": 1.0},
        ).status_code
        == 403
    )
    assert (
        client.get("/api/orders/ORD-1041", headers=rest2_headers).status_code == 403
    )


def test_cross_user_profile_order_and_delivery_isolation(client):
    # Register a second customer and a second delivery partner
    client.post(
        "/api/auth/register/customer",
        json={
            "name": "Second Customer",
            "email": "second.cust@example.com",
            "phone": "+91 97111 22334",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
            "address": "88 MG Road",
        },
    )
    client.post(
        "/api/auth/register/delivery",
        json={
            "name": "Second Partner",
            "email": "second.deliv@example.com",
            "phone": "+91 97222 33445",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
            "address": "Indiranagar Hub",
        },
    )

    cust2_headers = get_auth_headers(client, "second.cust@example.com", "StrongPass123")
    deliv1_headers = get_auth_headers(client, "rohan.courier@demo.local")
    deliv2_headers = get_auth_headers(client, "second.deliv@example.com", "StrongPass123")

    # Second customer cannot view Aarav's order ORD-1041 -> 403
    assert client.get("/api/orders/ORD-1041", headers=cust2_headers).status_code == 403

    # Second customer cannot access Aarav's profile or modify own role -> 403
    assert (
        client.get(
            "/api/users/profile?user_id=cust-demo-001",
            headers=cust2_headers,
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/api/users/profile",
            headers=cust2_headers,
            json={"role": "RESTAURANT"},
        ).status_code
        == 403
    )

    # Partner 1 claims ORD-1041; Partner 2 cannot update Partner 1's delivery -> 403
    assign = client.post(
        "/api/deliveries/assign",
        headers=deliv1_headers,
        json={"order_id": "ORD-1041"},
    )
    delivery_id = assign.get_json()["data"]["delivery"]["delivery_id"]
    assert (
        client.put(
            f"/api/deliveries/{delivery_id}/status",
            headers=deliv2_headers,
            json={"status": "PICKED_UP"},
        ).status_code
        == 403
    )
