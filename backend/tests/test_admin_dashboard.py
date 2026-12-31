import json
from app.services.auth_service import AuthService
from tests.conftest import get_auth_headers


def _provision_and_login_admin(app, client, email="ops.admin@cravecloud.local"):
    with app.app_context():
        AuthService.provision_admin(
            name="System Administrator",
            email=email,
            phone="+91 98000 11223",
            password="AdminStrongPass123!",
        )
    return get_auth_headers(client, email, "AdminStrongPass123!")


def test_public_admin_registration_blocked_and_role_guards(app, client):
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")
    restaurant_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    partner_headers = get_auth_headers(client, "rohan.courier@demo.local")

    # Public registration endpoints must reject role="ADMIN" / never allow ADMIN signup
    reg_attempt = client.post(
        "/api/auth/register/customer",
        json={
            "name": "Fake Admin",
            "email": "fake.admin@demo.local",
            "phone": "+91 9999988888",
            "password": "Password123!",
            "confirm_password": "Password123!",
            "address": "HQ",
            "role": "ADMIN",
        },
    )
    assert reg_attempt.status_code == 422

    # Self role escalation via profile update must be forbidden
    esc = client.put(
        "/api/users/profile",
        headers=customer_headers,
        json={"role": "ADMIN"},
    )
    assert esc.status_code == 403

    # Non-admin roles are rejected across all admin endpoints
    for endpoint in (
        "/api/admin/dashboard",
        "/api/admin/users",
        "/api/admin/restaurants",
        "/api/admin/delivery-partners",
        "/api/admin/orders",
        "/api/admin/audit-logs",
        "/api/admin/settings",
    ):
        assert client.get(endpoint).status_code == 401
        assert client.get(endpoint, headers=customer_headers).status_code == 403
        assert client.get(endpoint, headers=restaurant_headers).status_code == 403
        assert client.get(endpoint, headers=partner_headers).status_code == 403


def test_admin_dashboard_users_search_and_self_lockout_protection(app, client):
    admin_headers = _provision_and_login_admin(app, client)

    dash = client.get("/api/admin/dashboard", headers=admin_headers)
    assert dash.status_code == 200
    stats = dash.get_json()["data"]["stats"]
    assert stats["total_customers"] >= 1
    assert stats["total_restaurants"] >= 2
    assert stats["total_delivery_partners"] >= 1
    assert stats["total_orders"] >= 1

    # Search and role filter on users
    cust_only = client.get("/api/admin/users?role=CUSTOMER&search=Aarav", headers=admin_headers)
    assert cust_only.status_code == 200
    cust_items = cust_only.get_json()["data"]["users"]
    assert len(cust_items) == 1
    assert cust_items[0]["email"] == "aarav.customer@demo.local"
    assert "password_hash" not in cust_items[0]

    # Cannot deactivate own active admin account
    me_res = client.get("/api/auth/me", headers=admin_headers).get_json()["data"]["user"]
    self_suspend = client.patch(
        f"/api/admin/users/{me_res['user_id']}/status",
        headers=admin_headers,
        json={"status": "SUSPENDED", "reason": "Self-lockout check"},
    )
    assert self_suspend.status_code == 409

    # Suspend customer account -> immediately loses access, then reactivate
    cust_id = cust_items[0]["user_id"]
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")
    susp = client.patch(
        f"/api/admin/users/{cust_id}/status",
        headers=admin_headers,
        json={"status": "SUSPENDED", "reason": "Policy review"},
    )
    assert susp.status_code == 200
    assert susp.get_json()["data"]["user"]["account_status"] == "SUSPENDED"

    # Suspended user cannot call protected routes or login
    assert client.get("/api/users/profile", headers=cust_headers).status_code == 401
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "aarav.customer@demo.local", "password": "DemoPass123"},
        ).status_code
        == 401
    )

    react = client.patch(
        f"/api/admin/users/{cust_id}/status",
        headers=admin_headers,
        json={"status": "ACTIVE", "reason": "Verified"},
    )
    assert react.status_code == 200
    assert react.get_json()["data"]["user"]["account_status"] == "ACTIVE"


def test_admin_restaurant_partner_orders_preservation_and_audit_logs(app, client):
    admin_headers = _provision_and_login_admin(app, client, "ops2.admin@cravecloud.local")
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")
    partner_headers = get_auth_headers(client, "rohan.courier@demo.local")

    # Complete a delivery so history exists before partner suspension
    assert client.post("/api/delivery/ORD-1041/accept", headers=partner_headers).status_code == 201
    for st in ("PICKED_UP", "IN_TRANSIT", "DELIVERED"):
        assert (
            client.patch(
                "/api/delivery/ORD-1041/status",
                headers=partner_headers,
                json={"status": st},
            ).status_code
            == 200
        )

    # Suspend rest-001 -> hidden from public browse & blocked from orders, historical ORD-1041 preserved
    rest_susp = client.patch(
        "/api/admin/restaurants/rest-001/status",
        headers=admin_headers,
        json={"status": "SUSPENDED", "reason": "Hygiene inspection pause"},
    )
    assert rest_susp.status_code == 200
    assert rest_susp.get_json()["data"]["restaurant"]["account_status"] == "SUSPENDED"

    public_list = client.get("/api/restaurants").get_json()["data"]["restaurants"]
    assert all(r["restaurant_id"] != "rest-001" for r in public_list)

    blocked_order = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "restaurant_id": "rest-001",
            "delivery_address": "10 Main Rd, Bengaluru",
            "items": [{"menu_id": "menu-001", "quantity": 1}],
        },
    )
    assert blocked_order.status_code == 409

    # Historical order stays queryable by Admin & Customer
    admin_orders = client.get(
        "/api/admin/orders?restaurant_id=rest-001&status=DELIVERED",
        headers=admin_headers,
    )
    assert admin_orders.status_code == 200
    assert any(o["order_id"] == "ORD-1041" for o in admin_orders.get_json()["data"]["orders"])
    assert client.get("/api/orders/ORD-1041", headers=customer_headers).status_code == 200

    # Delivery partner suspension preserves delivery history
    part_susp = client.patch(
        "/api/admin/delivery-partners/deliv-demo-001/status",
        headers=admin_headers,
        json={"status": "SUSPENDED", "reason": "Shift audit"},
    )
    assert part_susp.status_code == 200
    partner_detail = client.get(
        "/api/admin/delivery-partners/deliv-demo-001", headers=admin_headers
    ).get_json()["data"]
    assert partner_detail["stats"]["completed_deliveries"] >= 1

    # Audit logs recorded both actions, contain no secrets, and cannot be mutated via API
    audits_res = client.get("/api/admin/audit-logs", headers=admin_headers)
    assert audits_res.status_code == 200
    logs = audits_res.get_json()["data"]["audit_logs"]
    actions = {l["action"] for l in logs}
    assert "RESTAURANT_STATUS_UPDATED" in actions
    assert "DELIVERY_PARTNER_STATUS_UPDATED" in actions
    serialized = json.dumps(logs).lower()
    assert "password" not in serialized
    assert "secret" not in serialized

    assert client.delete("/api/admin/audit-logs", headers=admin_headers).status_code in (404, 405)

    # Platform settings endpoint hides secrets
    settings_res = client.get("/api/admin/settings", headers=admin_headers)
    assert settings_res.status_code == 200
    settings_json = json.dumps(settings_res.get_json()).lower()
    assert "secret_key" not in settings_json
    assert "jwt_secret" not in settings_json
