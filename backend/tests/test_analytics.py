from datetime import datetime, timezone
from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.services.analytics_service import IdempotentOrderRollup, sanitize_csv_cell
from app.services.auth_service import AuthService
from tests.conftest import get_auth_headers


def _login_admin(app, client, email="bi.admin@cravecloud.local"):
    with app.app_context():
        AuthService.provision_admin(
            name="BI Admin",
            email=email,
            phone="+91 98000 55443",
            password="AdminStrongPass123!",
        )
    return get_auth_headers(client, email, "AdminStrongPass123!")


def _seed_known_analytics_orders(app):
    with app.app_context():
        target_day = "2026-11-15"
        orders = [
            {
                "order_id": "ORD-ANA-1",
                "customer_id": "cust-demo-001",
                "restaurant_id": "rest-001",
                "delivery_partner_id": "deliv-demo-001",
                "items": [{"menu_id": "menu-001", "food_name": "Royal Chicken Dum Biryani", "quantity": 1, "unit_price": 300.0}],
                "subtotal": 300.0,
                "delivery_fee": 0.0,
                "total_amount": 300.0,
                "delivery_address": "10 Main St",
                "order_status": "DELIVERED",
                "payment_method": "COD",
                "payment_status": "PAID",
                "created_at": f"{target_day}T08:00:00Z",
                "updated_at": f"{target_day}T08:30:00Z",
            },
            {
                "order_id": "ORD-ANA-2",
                "customer_id": "cust-demo-001",
                "restaurant_id": "rest-001",
                "delivery_partner_id": None,
                "items": [{"menu_id": "menu-002", "food_name": "Paneer", "quantity": 1, "unit_price": 500.0}],
                "subtotal": 500.0,
                "delivery_fee": 0.0,
                "total_amount": 500.0,
                "delivery_address": "10 Main St",
                "order_status": "PENDING",
                "payment_method": "COD",
                "payment_status": "PENDING",
                "created_at": f"{target_day}T09:00:00Z",
                "updated_at": f"{target_day}T09:00:00Z",
            },
            {
                "order_id": "ORD-ANA-3",
                "customer_id": "cust-demo-001",
                "restaurant_id": "rest-002",
                "delivery_partner_id": None,
                "items": [{"menu_id": "menu-005", "food_name": "Pizza", "quantity": 1, "unit_price": 999.0}],
                "subtotal": 999.0,
                "delivery_fee": 0.0,
                "total_amount": 999.0,
                "delivery_address": "10 Main St",
                "order_status": "CANCELLED",
                "payment_method": "COD",
                "payment_status": "CANCELLED",
                "created_at": f"{target_day}T10:00:00Z",
                "updated_at": f"{target_day}T10:05:00Z",
            },
        ]
        for o in orders:
            OrderRepository.create(o)

        # Delivery with exact 25.0 minute duration (picked_up -> delivered)
        DeliveryRepository._table().put_item(
            Item={
                "delivery_id": "DEL-ANA-1",
                "order_id": "ORD-ANA-1",
                "delivery_partner_id": "deliv-demo-001",
                "pickup_status": "PICKED_UP",
                "delivery_status": "DELIVERED",
                "pickup_address": "18 Residency Rd",
                "delivery_address": "10 Main St",
                "assigned_at": f"{target_day}T08:05:00Z",
                "picked_up_at": f"{target_day}T08:10:00Z",
                "delivered_at": f"{target_day}T08:35:00Z",
            }
        )
        # Delivery with missing timestamps -> must be excluded cleanly from duration average
        DeliveryRepository._table().put_item(
            Item={
                "delivery_id": "DEL-ANA-2",
                "order_id": "ORD-1041",
                "delivery_partner_id": "deliv-demo-001",
                "pickup_status": "PENDING",
                "delivery_status": "ASSIGNED",
                "pickup_address": "18 Residency Rd",
                "delivery_address": "402 Lotus",
                "assigned_at": f"{target_day}T09:15:00Z",
            }
        )


def test_analytics_access_restricted_to_admin(client):
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")
    rest_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    part_headers = get_auth_headers(client, "rohan.courier@demo.local")

    for ep in (
        "/api/admin/analytics/overview",
        "/api/admin/analytics/orders",
        "/api/admin/analytics/revenue",
        "/api/admin/analytics/restaurants",
        "/api/admin/analytics/delivery",
        "/api/admin/analytics/customers",
        "/api/admin/analytics/export?type=summary",
    ):
        assert client.get(ep).status_code == 401
        assert client.get(ep, headers=cust_headers).status_code == 403
        assert client.get(ep, headers=rest_headers).status_code == 403
        assert client.get(ep, headers=part_headers).status_code == 403


def test_analytics_calculations_date_filters_and_empty_dataset(app, client):
    admin_headers = _login_admin(app, client)
    _seed_known_analytics_orders(app)

    target_day = "2026-11-15"
    qs = f"range=custom&start_date={target_day}&end_date={target_day}"

    # Overview for today returns 200 without error
    assert client.get("/api/admin/analytics/overview?range=today", headers=admin_headers).status_code == 200

    # Overview for isolated known dataset window
    ov_res = client.get(f"/api/admin/analytics/overview?{qs}", headers=admin_headers)
    assert ov_res.status_code == 200
    ov = ov_res.get_json()["data"]
    # 3 orders: 1 DELIVERED (300), 1 PENDING (500), 1 CANCELLED (999)
    assert ov["total_orders"] == 3
    assert ov["completed_orders"] == 1
    assert ov["pending_orders"] == 1
    assert ov["cancelled_orders"] == 1
    assert ov["qualifying_orders"] == 2
    assert ov["total_order_value"] == 800.0
    assert ov["delivered_order_value"] == 300.0
    assert ov["average_order_value"] == 400.0  # 800 / 2
    assert ov["completion_rate"] == 33.33  # 1 / 3 * 100
    assert "Order value reflects COD" in ov["metric_disclaimer"]

    # Order trends grouped by day / week / month
    for gb in ("day", "week", "month"):
        ord_res = client.get(
            f"/api/admin/analytics/orders?{qs}&group_by={gb}",
            headers=admin_headers,
        )
        assert ord_res.status_code == 200
        trends = ord_res.get_json()["data"]["trends"]
        assert len(trends) == 1
        assert trends[0]["total_orders"] == 3
        assert trends[0]["completed_orders"] == 1
        assert trends[0]["cancelled_orders"] == 1

    # Revenue / Order Value endpoint
    rev = client.get(f"/api/admin/analytics/revenue?{qs}", headers=admin_headers).get_json()["data"]
    assert rev["summary"]["metric_type"] == "GROSS_ORDER_VALUE"
    assert rev["summary"]["total_order_value"] == 800.0
    assert rev["summary"]["average_order_value"] == 400.0

    # Restaurant performance
    rest_data = client.get(f"/api/admin/analytics/restaurants?{qs}", headers=admin_headers).get_json()["data"]
    r1 = next(r for r in rest_data["restaurants"] if r["restaurant_id"] == "rest-001")
    assert r1["total_orders"] == 2
    assert r1["completed_orders"] == 1
    assert r1["order_value"] == 800.0
    assert r1["completion_rate"] == 50.0

    # Delivery duration (DEL-ANA-1 is 25.0 mins; DEL-ANA-2 missing delivered_at is excluded!)
    deliv = client.get(f"/api/admin/analytics/delivery?{qs}", headers=admin_headers).get_json()["data"]
    assert deliv["total_completed_deliveries"] == 1
    assert deliv["active_deliveries"] == 1
    assert deliv["average_delivery_duration_minutes"] == 25.0
    assert deliv["duration_sample_size"] == 1

    # Customer analytics (repeat customer detected, zero PII exposed)
    cust = client.get(f"/api/admin/analytics/customers?{qs}", headers=admin_headers).get_json()["data"]
    assert cust["total_registered_customers"] >= 1
    assert cust["ordering_customers"] == 1
    assert cust["repeat_customers"] == 1  # cust-demo-001 has 2 non-cancelled orders today
    assert cust["average_orders_per_customer"] == 2.0
    for c_row in cust["customer_activity"]:
        assert "email" not in c_row
        assert "phone" not in c_row
        assert "address" not in c_row

    # Empty date window returns zeros/nulls gracefully without division by zero
    empty_ov = client.get(
        "/api/admin/analytics/overview?range=custom&start_date=2020-01-01&end_date=2020-01-31",
        headers=admin_headers,
    )
    assert empty_ov.status_code == 200
    e_data = empty_ov.get_json()["data"]
    assert e_data["total_orders"] == 0
    assert e_data["total_order_value"] == 0.0
    assert e_data["average_order_value"] is None
    assert e_data["completion_rate"] is None

    empty_deliv = client.get(
        "/api/admin/analytics/delivery?range=custom&start_date=2020-01-01&end_date=2020-01-31",
        headers=admin_headers,
    ).get_json()["data"]
    assert empty_deliv["average_delivery_duration_minutes"] is None

    # Invalid date ranges rejected with 422
    assert (
        client.get(
            "/api/admin/analytics/overview?range=custom&start_date=2026-05-10&end_date=2026-05-01",
            headers=admin_headers,
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/api/admin/analytics/overview?range=invalid_key",
            headers=admin_headers,
        ).status_code
        == 422
    )
    assert (
        client.get(
            "/api/admin/analytics/orders?group_by=hourly",
            headers=admin_headers,
        ).status_code
        == 422
    )


def test_csv_export_formula_injection_protection_and_rollup_idempotency(app, client):
    admin_headers = _login_admin(app, client, "bi2.admin@cravecloud.local")

    # Create a restaurant whose name begins with a spreadsheet formula payload
    with app.app_context():
        RestaurantRepository.create(
            {
                "restaurant_id": "rest-csv-evil",
                "owner_id": "rest-owner-001",
                "restaurant_name": "=CMD|' /C calc'!A0",
                "description": "Formula test",
                "address": "1 Test St",
                "cuisine": "Pizza",
                "image_url": "",
                "is_open": True,
                "created_at": "2026-12-01T10:00:00Z",
                "updated_at": "2026-12-01T10:00:00Z",
            }
        )

    assert sanitize_csv_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("@HYPERLINK") == "'@HYPERLINK"
    assert sanitize_csv_cell("-2+3") == "'-2+3"

    for kind in ("orders", "restaurants", "delivery", "customers", "summary"):
        res = client.get(
            f"/api/admin/analytics/export?type={kind}&range=30d",
            headers=admin_headers,
        )
        assert res.status_code == 200
        assert "text/csv" in res.content_type
        assert f"cravecloud-{kind}-" in res.headers.get("Content-Disposition", "")
        if kind == "restaurants":
            csv_text = res.get_data(as_text=True)
            assert "'=CMD|' /C calc'!A0" in csv_text

    # Idempotent aggregation deduplication check
    rollup = IdempotentOrderRollup()
    assert rollup.apply_event("ORD-1#CREATED", "2026-12-10T10:00:00Z", "DELIVERED", 450.0) is True
    assert rollup.apply_event("ORD-1#CREATED", "2026-12-10T10:00:00Z", "DELIVERED", 450.0) is False
    bucket = rollup.daily_buckets["2026-12-10"]
    assert bucket["total_orders"] == 1
    assert bucket["completed_orders"] == 1
    assert bucket["order_value"] == 450.0
