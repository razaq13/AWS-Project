from unittest.mock import patch
import boto3
from botocore.exceptions import ClientError
from moto import mock_aws
from app.aws.sns_client import SnsClient, get_sns_client
from app.repositories.notification_repository import NotificationRepository
from app.services.notification_service import NotificationService
from tests.conftest import get_auth_headers


def test_sns_client_init_disabled_publish_and_moto_topic(app):
    with app.app_context():
        client = get_sns_client()
        assert client is not None

        # Disabled by default in local/testing config
        res_disabled = SnsClient.publish_event(
            {
                "event_id": "evt-disabled",
                "event_type": "ORDER_PLACED",
                "order_id": "ORD-1",
            }
        )
        assert res_disabled["status"] == "DISABLED"
        assert res_disabled["attempts"] == 0

        # Enabled with real Moto SNS topic
        sns = boto3.client("sns", region_name=app.config["AWS_REGION"])
        topic = sns.create_topic(Name="food-delivery-events")
        topic_arn = topic["TopicArn"]

        app.config["SNS_ENABLED"] = True
        app.config["SNS_TOPIC_ARN"] = topic_arn
        try:
            res_ok = SnsClient.publish_event(
                {
                    "event_id": "evt-ok-1",
                    "event_type": "ORDER_PLACED",
                    "order_id": "ORD-2",
                },
                subject="ORDER_PLACED - ORD-2",
            )
            assert res_ok["status"] == "PUBLISHED"
            assert res_ok["message_id"]
            assert res_ok["attempts"] == 1
        finally:
            app.config["SNS_ENABLED"] = False
            app.config["SNS_TOPIC_ARN"] = None


def test_sns_transient_failure_bounded_retry_and_outbox_recovery(app, client):
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")
    restaurant_headers = get_auth_headers(client, "meera.kitchen@demo.local")

    with app.app_context():
        app.config["SNS_ENABLED"] = True
        app.config["SNS_TOPIC_ARN"] = "arn:aws:sns:ap-south-1:123456789012:test-topic"
        app.config["SNS_MAX_RETRIES"] = 2
        app.config["SNS_RETRY_BASE_DELAY"] = 0.0

    try:
        err = ClientError(
            {
                "Error": {"Code": "InternalError", "Message": "Simulated SNS outage"},
                "ResponseMetadata": {"HTTPStatusCode": 500},
            },
            "Publish",
        )
        with patch("app.aws.sns_client.get_sns_client") as mock_get_sns:
            mock_get_sns.return_value.publish.side_effect = err

            # Order creation MUST still succeed even when SNS fails
            order_res = client.post(
                "/api/orders",
                headers=customer_headers,
                json={
                    "restaurant_id": "rest-001",
                    "delivery_address": "14 Church Street, Bengaluru",
                    "payment_method": "COD",
                    "items": [{"menu_id": "menu-001", "quantity": 1}],
                },
            )
            assert order_res.status_code == 201
            order_id = order_res.get_json()["data"]["order"]["order_id"]
            # Bounded retry: attempted exactly SNS_MAX_RETRIES times (2), never infinite
            assert mock_get_sns.return_value.publish.call_count == 2

        with app.app_context():
            outbox = NotificationRepository.get_outbox(f"ORDER_PLACED#{order_id}")
            assert outbox is not None
            assert outbox["outbox_status"] == "FAILED"

            # Recover SNS and verify outbox retry transitions FAILED -> PUBLISHED
            sns = boto3.client("sns", region_name=app.config["AWS_REGION"])
            topic_arn = sns.create_topic(Name="recovered-topic")["TopicArn"]
            app.config["SNS_TOPIC_ARN"] = topic_arn

            retry_summary = NotificationService.retry_outbox_events(limit=10)
            assert retry_summary["processed"] >= 1
            recovered = NotificationRepository.get_outbox(f"ORDER_PLACED#{order_id}")
            assert recovered["outbox_status"] == "PUBLISHED"
            assert recovered["sns_message_id"]
    finally:
        with app.app_context():
            app.config["SNS_ENABLED"] = False
            app.config["SNS_TOPIC_ARN"] = None
            app.config["SNS_MAX_RETRIES"] = 3


def test_full_order_and_delivery_notification_lifecycle_and_pii_safety(app, client):
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")
    restaurant_headers = get_auth_headers(client, "meera.kitchen@demo.local")
    partner_headers = get_auth_headers(client, "rohan.courier@demo.local")

    published_messages = []

    class _FakeSns:
        def publish(self, **kwargs):
            published_messages.append(kwargs)
            return {"MessageId": f"msg-{len(published_messages)}"}

    with app.app_context():
        app.config["SNS_ENABLED"] = True
        app.config["SNS_TOPIC_ARN"] = "arn:aws:sns:ap-south-1:123456789012:events"

    try:
        with patch("app.aws.sns_client.get_sns_client", return_value=_FakeSns()):
            # 1. Failed order creation must emit zero notifications
            bad_order = client.post(
                "/api/orders",
                headers=customer_headers,
                json={"restaurant_id": "nonexistent", "items": [{"menu_id": "menu-001", "quantity": 1}]},
            )
            assert bad_order.status_code == 404
            assert len(published_messages) == 0

            # 2. Place valid order -> ORDER_PLACED
            o1 = client.post(
                "/api/orders",
                headers=customer_headers,
                json={
                    "restaurant_id": "rest-001",
                    "delivery_address": "22B MG Road, Bengaluru",
                    "items": [{"menu_id": "menu-001", "quantity": 1}],
                },
            )
            assert o1.status_code == 201
            order1_id = o1.get_json()["data"]["order"]["order_id"]

            # Place second order for rejection test
            o2 = client.post(
                "/api/orders",
                headers=customer_headers,
                json={
                    "restaurant_id": "rest-001",
                    "delivery_address": "22B MG Road, Bengaluru",
                    "items": [{"menu_id": "menu-001", "quantity": 1}],
                },
            )
            order2_id = o2.get_json()["data"]["order"]["order_id"]

            # 3. Restaurant rejects order 2 -> ORDER_REJECTED
            assert (
                client.put(
                    f"/api/orders/{order2_id}/status",
                    headers=restaurant_headers,
                    json={"status": "REJECTED"},
                ).status_code
                == 200
            )

            # 4. Restaurant accepts, prepares, marks order 1 ready -> ORDER_ACCEPTED, ORDER_READY
            for status in ("ACCEPTED", "PREPARING", "READY_FOR_PICKUP"):
                assert (
                    client.put(
                        f"/api/orders/{order1_id}/status",
                        headers=restaurant_headers,
                        json={"status": status},
                    ).status_code
                    == 200
                )

            # 5. Delivery partner accepts -> DELIVERY_ASSIGNED
            assert client.post(f"/api/delivery/{order1_id}/accept", headers=partner_headers).status_code == 201

            # 6. Partner picks up, in transit, delivers -> ORDER_PICKED_UP, ORDER_IN_TRANSIT, ORDER_DELIVERED
            for d_status in ("PICKED_UP", "IN_TRANSIT", "DELIVERED"):
                assert (
                    client.patch(
                        f"/api/delivery/{order1_id}/status",
                        headers=partner_headers,
                        json={"status": d_status},
                    ).status_code
                    == 200
                )

        event_types = [
            msg["MessageAttributes"]["event_type"]["StringValue"]
            for msg in published_messages
        ]
        for expected in (
            "ORDER_PLACED",
            "ORDER_REJECTED",
            "ORDER_ACCEPTED",
            "ORDER_READY",
            "DELIVERY_ASSIGNED",
            "ORDER_PICKED_UP",
            "ORDER_IN_TRANSIT",
            "ORDER_DELIVERED",
        ):
            assert expected in event_types

        # Ensure SNS topic payloads never leak customer street address, phone, email, or passwords
        combined_sns_text = " ".join(msg["Message"] for msg in published_messages)
        assert "22B MG Road" not in combined_sns_text
        assert "Aarav Sharma" not in combined_sns_text
        assert "aarav.customer@demo.local" not in combined_sns_text
        assert "password" not in combined_sns_text.lower()

        # Verify in-app notifications per role
        cust_notifs = client.get("/api/notifications", headers=customer_headers).get_json()["data"]
        rest_notifs = client.get("/api/notifications", headers=restaurant_headers).get_json()["data"]
        part_notifs = client.get("/api/notifications", headers=partner_headers).get_json()["data"]

        assert cust_notifs["unread_count"] >= 7
        assert rest_notifs["unread_count"] >= 4
        assert part_notifs["unread_count"] >= 1
    finally:
        with app.app_context():
            app.config["SNS_ENABLED"] = False
            app.config["SNS_TOPIC_ARN"] = None


def test_notification_ownership_read_controls_duplicates_and_preferences(app, client):
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")
    restaurant_headers = get_auth_headers(client, "meera.kitchen@demo.local")

    # Emit duplicate event twice with identical event_id
    with app.app_context():
        first = NotificationService.emit_event(
            event_type="ORDER_PLACED",
            order_id="ORD-DUP-1",
            recipients=[
                {
                    "user_id": "cust-demo-001",
                    "title": "Duplicate Guard Test",
                    "message": "First delivery only.",
                }
            ],
            event_id="ORDER_PLACED#ORD-DUP-1",
        )
        second = NotificationService.emit_event(
            event_type="ORDER_PLACED",
            order_id="ORD-DUP-1",
            recipients=[
                {
                    "user_id": "cust-demo-001",
                    "title": "Duplicate Guard Test",
                    "message": "Should be skipped.",
                }
            ],
            event_id="ORDER_PLACED#ORD-DUP-1",
        )
        assert first["duplicate_skipped"] is False
        assert first["notifications_created"] == 1
        assert second["duplicate_skipped"] is True
        assert second["notifications_created"] == 0

    # Customer lists own notifications; cannot request another user's notifications
    assert client.get("/api/notifications?user_id=rest-owner-001", headers=customer_headers).status_code == 403

    list_res = client.get("/api/notifications", headers=customer_headers).get_json()["data"]
    assert list_res["count"] == 1
    notif_id = list_res["notifications"][0]["notification_id"]

    # Restaurant user cannot mark customer's notification as read
    assert client.patch(f"/api/notifications/{notif_id}/read", headers=restaurant_headers).status_code == 403

    # Customer marks single notification read
    mark_one = client.patch(f"/api/notifications/{notif_id}/read", headers=customer_headers)
    assert mark_one.status_code == 200
    assert mark_one.get_json()["data"]["notification"]["is_read"] is True
    assert client.get("/api/notifications/unread-count", headers=customer_headers).get_json()["data"]["unread_count"] == 0

    # Add two more, then mark all as read
    client.post("/api/notifications/test", headers=customer_headers, json={"title": "T1", "message": "M1"})
    client.post("/api/notifications/test", headers=customer_headers, json={"title": "T2", "message": "M2"})
    assert client.get("/api/notifications/unread-count", headers=customer_headers).get_json()["data"]["unread_count"] == 2

    mark_all = client.patch("/api/notifications/read-all", headers=customer_headers)
    assert mark_all.status_code == 200
    assert mark_all.get_json()["data"]["unread_count"] == 0

    # Notification preferences opt-out skips optional user notifications without breaking order placement
    pref_res = client.put(
        "/api/notifications/preferences",
        headers=customer_headers,
        json={"enabled": False},
    )
    assert pref_res.status_code == 200
    assert pref_res.get_json()["data"]["preferences"]["enabled"] is False

    order_res = client.post(
        "/api/orders",
        headers=customer_headers,
        json={
            "restaurant_id": "rest-001",
            "delivery_address": "12 Park Avenue, Bengaluru",
            "items": [{"menu_id": "menu-001", "quantity": 1}],
        },
    )
    assert order_res.status_code == 201
    # Customer unread count stays 0 while muted
    assert client.get("/api/notifications/unread-count", headers=customer_headers).get_json()["data"]["unread_count"] == 0
