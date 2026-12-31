from flask import Blueprint, current_app, jsonify
from app.aws.dynamodb import check_dynamodb_connection
from app.utils.responses import success_response

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health_check():
    """Verify that the Flask API process is alive."""
    return (
        jsonify(
            {
                "status": "ok",
                "message": "Food Delivery API is running",
            }
        ),
        200,
    )


@health_bp.get("/health/ready")
def readiness_check():
    """Verify runtime connectivity to Amazon DynamoDB without exposing AWS secrets."""
    try:
        check_dynamodb_connection()
        return (
            jsonify(
                {
                    "status": "ready",
                    "environment": current_app.config.get("ENV_NAME", "development"),
                    "dynamodb": "connected",
                    "sns_enabled": bool(current_app.config.get("SNS_ENABLED", False)),
                }
            ),
            200,
        )
    except Exception:
        current_app.logger.exception("Readiness check failed: DynamoDB unreachable")
        return (
            jsonify(
                {
                    "status": "unhealthy",
                    "dynamodb": "unreachable",
                    "message": "Database connectivity check failed.",
                }
            ),
            503,
        )


@health_bp.get("/version")
def api_version():
    """Return API version and active environment metadata."""
    return success_response(
        data={
            "name": current_app.config.get("APP_NAME"),
            "version": current_app.config.get("APP_VERSION"),
            "environment": current_app.config.get("ENV_NAME", "development"),
        },
        message="API version retrieved successfully",
    )
