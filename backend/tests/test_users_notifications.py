from tests.conftest import get_auth_headers


def test_user_profile_and_role_protection(client):
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")

    # Listing all users across roles is forbidden for standard customer
    list_forbidden = client.get("/api/users", headers=customer_headers)
    assert list_forbidden.status_code == 403

    profile_res = client.get("/api/users/profile", headers=customer_headers)
    assert profile_res.status_code == 200
    assert profile_res.get_json()["data"]["user"]["name"] == "Aarav Sharma"
    assert "password_hash" not in profile_res.get_json()["data"]["user"]

    upd_res = client.put(
        "/api/users/profile",
        headers=customer_headers,
        json={"name": "Aarav S.", "phone": "+91 98765 00000"},
    )
    assert upd_res.status_code == 200
    assert upd_res.get_json()["data"]["user"]["name"] == "Aarav S."


def test_notification_placeholder_endpoints(client):
    customer_headers = get_auth_headers(client, "aarav.customer@demo.local")

    post_res = client.post(
        "/api/notifications/test",
        headers=customer_headers,
        json={
            "title": "Order Accepted",
            "message": "Your kitchen accepted the order.",
        },
    )
    assert post_res.status_code == 201
    notif = post_res.get_json()["data"]["notification"]
    assert notif["channel"] == "DEVELOPMENT_PLACEHOLDER"

    list_res = client.get("/api/notifications", headers=customer_headers)
    assert list_res.status_code == 200
    assert list_res.get_json()["data"]["count"] == 1
