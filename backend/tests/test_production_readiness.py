import json
from pathlib import Path
from unittest.mock import patch
import pytest
from app import create_app
from app.config import validate_production_config

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_wsgi_module_and_production_config(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "A" * 48)
    monkeypatch.setenv("JWT_SECRET_KEY", "B" * 48)
    monkeypatch.setenv("CORS_ORIGINS", "https://food.example.com")

    prod_app = create_app("production")
    assert prod_app.config["ENV_NAME"] == "production"
    assert prod_app.config["DEBUG"] is False
    assert prod_app.config["TESTING"] is False
    assert prod_app.config["DYNAMODB_ENDPOINT_URL"] is None
    assert validate_production_config(prod_app.config) == []

    # Import wsgi module cleanly too
    import wsgi
    assert wsgi.app is not None

    # Placeholder secrets must be rejected when strict validation is enabled
    monkeypatch.setenv("SECRET_KEY", "dev-only-secret-key-not-for-production")
    monkeypatch.setenv("STRICT_PRODUCTION_VALIDATION", "true")
    with pytest.raises(RuntimeError):
        create_app("production")


def test_readiness_endpoint_and_security_headers(client):
    res_ready = client.get("/api/health/ready")
    assert res_ready.status_code == 200
    body = res_ready.get_json()
    assert body["status"] == "ready"
    assert body["dynamodb"] == "connected"
    assert res_ready.headers.get("X-Content-Type-Options") == "nosniff"
    assert res_ready.headers.get("X-Frame-Options") == "DENY"

    # Simulate DynamoDB connectivity failure -> sanitized 503 JSON
    with patch(
        "app.routes.health_routes.check_dynamodb_connection",
        side_effect=RuntimeError("internal-aws-secret-trace"),
    ):
        fail_res = client.get("/api/health/ready")
        assert fail_res.status_code == 503
        fail_json = fail_res.get_json()
        assert fail_json["status"] == "unhealthy"
        assert fail_json["dynamodb"] == "unreachable"
        assert "internal-aws-secret-trace" not in json.dumps(fail_json)


def test_iam_and_security_group_templates_least_privilege():
    iam_dir = PROJECT_ROOT / "infra" / "iam"
    trust = json.loads((iam_dir / "ec2-trust-policy.json").read_text(encoding="utf-8"))
    assert trust["Statement"][0]["Principal"]["Service"] == "ec2.amazonaws.com"
    assert trust["Statement"][0]["Action"] == "sts:AssumeRole"

    for fname in ("dynamodb-policy.json", "sns-policy.json", "application-role-policy.json"):
        policy = json.loads((iam_dir / fname).read_text(encoding="utf-8"))
        for stmt in policy["Statement"]:
            actions = stmt["Action"] if isinstance(stmt["Action"], list) else [stmt["Action"]]
            resources = stmt["Resource"] if isinstance(stmt["Resource"], list) else [stmt["Resource"]]
            assert "*" not in actions
            assert "dynamodb:Scan" not in actions
            assert "dynamodb:DeleteTable" not in actions
            assert all(r != "*" for r in resources)

    sg = json.loads((PROJECT_ROOT / "deploy" / "security-group-rules.json").read_text(encoding="utf-8"))
    ssh_rules = [r for r in sg["inbound_rules"] if r["port"] == 22]
    assert len(ssh_rules) == 1
    assert ssh_rules[0]["source"] != "0.0.0.0/0"
