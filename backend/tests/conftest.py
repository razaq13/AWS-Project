import os
import pytest
from moto import mock_aws
from app import create_app
from app.aws.dynamodb import get_dynamodb_client
from app.aws.schema import ensure_tables_exist
from app.aws.seed import seed_sample_data
from app.extensions import clear_revoked_jtis
from app.models.notification_model import NotificationModel


@pytest.fixture(autouse=True)
def aws_mock_dynamodb(monkeypatch):
    """Run every test inside an isolated Moto AWS DynamoDB environment."""
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")

    clear_revoked_jtis()
    NotificationModel.clear()

    with mock_aws():
        app = create_app("testing")
        with app.app_context():
            client = get_dynamodb_client()
            ensure_tables_exist(client, app.config)
            seed_sample_data()
        yield

    clear_revoked_jtis()
    NotificationModel.clear()


@pytest.fixture
def app():
    return create_app("testing")


@pytest.fixture
def client(app):
    return app.test_client()


def clear_client_cookies(client):
    for cookie_name in (
        "access_token_cookie",
        "refresh_token_cookie",
        "csrf_access_token",
        "csrf_refresh_token",
    ):
        client.delete_cookie(cookie_name)


def get_auth_headers(client, email, password="DemoPass123"):
    """Sign in via /api/auth/login and return Bearer headers (clearing cookies for multi-user tests)."""
    res = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.get_json()
    token = res.get_json()["data"]["access_token"]
    clear_client_cookies(client)
    return {"Authorization": f"Bearer {token}"}
