import pytest
from botocore.exceptions import ClientError, EndpointConnectionError
from app.aws.dynamodb import (
    check_dynamodb_connection,
    get_dynamodb_client,
    translate_dynamodb_error,
)
from app.aws.schema import ensure_tables_exist
from app.repositories.order_repository import OrderRepository
from app.utils.exceptions import (
    BadRequestError,
    ConflictError,
    InternalServerError,
    ServiceUnavailableError,
)
from tests.conftest import get_auth_headers


def test_dynamodb_connection_and_idempotent_table_init(app):
    with app.app_context():
        assert check_dynamodb_connection() is True
        client = get_dynamodb_client()
        second_run = ensure_tables_exist(client, app.config)
        assert second_run["created"] == []
        assert len(second_run["skipped"]) == 8
        assert "FoodDelivery_Carts" in second_run["skipped"]
        assert "FoodDelivery_Notifications" in second_run["skipped"]
        assert "FoodDelivery_AuditLogs" in second_run["skipped"]


def test_restaurant_pagination_with_cursor(client):
    page1 = client.get("/api/restaurants?limit=1")
    assert page1.status_code == 200
    d1 = page1.get_json()["data"]
    assert d1["count"] == 1
    assert d1["has_more"] is True
    assert d1["next_cursor"]

    page2 = client.get(f"/api/restaurants?limit=1&cursor={d1['next_cursor']}")
    assert page2.status_code == 200
    d2 = page2.get_json()["data"]
    assert d2["count"] == 1
    assert d2["restaurants"][0]["restaurant_id"] != d1["restaurants"][0]["restaurant_id"]


def test_customer_restaurant_and_delivery_queries(client):
    cust_headers = get_auth_headers(client, "aarav.customer@demo.local")
    rest_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    partner_headers = get_auth_headers(client, "rohan.courier@demo.local")

    # Customer places a new order -> persisted in FoodDelivery_Orders
    create_res = client.post(
        "/api/orders",
        headers=cust_headers,
        json={
            "restaurant_id": "rest-002",
            "delivery_address": "402 Lotus Residency, Bengaluru",
            "payment_method": "UPI",
            "items": [{"menu_id": "menu-005", "quantity": 1}],
        },
    )
    assert create_res.status_code == 201
    new_order_id = create_res.get_json()["data"]["order"]["order_id"]

    # Customer order history via customer-orders-index
    cust_orders = client.get("/api/orders", headers=cust_headers)
    assert cust_orders.status_code == 200
    cust_ids = {o["order_id"] for o in cust_orders.get_json()["data"]["orders"]}
    assert new_order_id in cust_ids
    assert "ORD-1041" in cust_ids

    # Restaurant 1 incoming/existing orders via restaurant-orders-index (should NOT see rest-002's order)
    rest1_orders = client.get("/api/orders", headers=rest_headers)
    assert rest1_orders.status_code == 200
    rest1_ids = {o["order_id"] for o in rest1_orders.get_json()["data"]["orders"]}
    assert "ORD-1041" in rest1_ids
    assert new_order_id not in rest1_ids

    # Delivery partner assigns ORD-1041 and queries FoodDelivery_Deliveries via partner-deliveries-index
    assign = client.post(
        "/api/deliveries/assign",
        headers=partner_headers,
        json={"order_id": "ORD-1041"},
    )
    assert assign.status_code == 201
    delivery = assign.get_json()["data"]["delivery"]
    assert delivery["pickup_address"] == "18, Residency Road, Ashok Nagar, Bengaluru"

    partner_deliveries = client.get("/api/deliveries", headers=partner_headers)
    assert partner_deliveries.status_code == 200
    assert partner_deliveries.get_json()["data"]["count"] == 1


def test_conditional_update_conflict_on_stale_order_status(app):
    with app.app_context():
        with pytest.raises(ConflictError):
            OrderRepository.update_status(
                order_id="ORD-1041",
                expected_status="PLACED",
                updates={"order_status": "ACCEPTED", "updated_at": "2026-12-10T09:00:00Z"},
            )


def test_dynamodb_error_translation_sanitization():
    with pytest.raises(ServiceUnavailableError):
        translate_dynamodb_error(
            ClientError(
                {"Error": {"Code": "ResourceNotFoundException", "Message": "secret-arn"}},
                "GetItem",
            )
        )

    with pytest.raises(ServiceUnavailableError):
        translate_dynamodb_error(
            ClientError(
                {"Error": {"Code": "ProvisionedThroughputExceededException", "Message": "throttled"}},
                "Query",
            )
        )

    with pytest.raises(BadRequestError):
        translate_dynamodb_error(
            ClientError(
                {"Error": {"Code": "ValidationException", "Message": "bad key"}},
                "Query",
            )
        )

    with pytest.raises(InternalServerError):
        translate_dynamodb_error(
            ClientError(
                {"Error": {"Code": "AccessDeniedException", "Message": "arn:aws:iam::123456:secret"}},
                "PutItem",
            )
        )

    with pytest.raises(ServiceUnavailableError):
        translate_dynamodb_error(
            EndpointConnectionError(endpoint_url="http://localhost:8000")
        )
