from app import create_app


def test_app_factory_configs():
    dev_app = create_app("development")
    test_app = create_app("testing")
    prod_app = create_app("production")

    assert dev_app.config["DEBUG"] is True
    assert test_app.config["TESTING"] is True
    assert prod_app.config["DEBUG"] is False


def test_health_endpoint_returns_ok(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {
        "status": "ok",
        "message": "Food Delivery API is running",
    }


def test_version_endpoint(client):
    response = client.get("/api/version")
    assert response.status_code == 200
    data = response.get_json()
    assert data["success"] is True
    assert data["data"]["version"] == "1.0.0"
    assert data["data"]["environment"] == "testing"


def test_cors_header_for_allowed_origin(client):
    response = client.get(
        "/api/health",
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 200
    assert response.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"


def test_not_found_returns_standard_json_error(client):
    response = client.get("/api/non-existent-route")
    assert response.status_code == 404
    data = response.get_json()
    assert data["success"] is False
    assert "message" in data
    assert "errors" in data
    assert data["code"] == "NOT_FOUND"
