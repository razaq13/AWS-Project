import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()


class BaseConfig:
    """Base configuration shared across all environments."""

    APP_NAME = "Next-Gen Online Food Delivery API"
    APP_VERSION = "1.0.0"

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
    JWT_SECRET_KEY = os.getenv(
        "JWT_SECRET_KEY", os.getenv("SECRET_KEY", "dev-jwt-secret-change-me")
    )

    # JWT Configuration (HttpOnly cookies + CSRF protection + Bearer fallback)
    JWT_TOKEN_LOCATION = ["cookies", "headers"]
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv("JWT_ACCESS_TOKEN_MINUTES", "15"))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.getenv("JWT_REFRESH_TOKEN_DAYS", "7"))
    )
    JWT_COOKIE_SECURE = os.getenv("JWT_COOKIE_SECURE", "false").lower() == "true"
    JWT_COOKIE_SAMESITE = os.getenv("JWT_COOKIE_SAMESITE", "Lax")
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_CSRF_IN_COOKIES = True
    JWT_ACCESS_COOKIE_PATH = "/"
    JWT_REFRESH_COOKIE_PATH = "/"

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ALLOWED_ORIGINS",
            os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"),
        ).split(",")
        if origin.strip()
    ]
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

    RATELIMIT_ENABLED = True
    RATELIMIT_DEFAULT = "300 per minute"
    RATELIMIT_STORAGE_URI = "memory://"

    # AWS & DynamoDB Configuration
    AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
    DYNAMODB_ENDPOINT_URL = os.getenv("DYNAMODB_ENDPOINT_URL") or None
    DYNAMODB_CONNECT_TIMEOUT = int(os.getenv("DYNAMODB_CONNECT_TIMEOUT", "5"))
    DYNAMODB_READ_TIMEOUT = int(os.getenv("DYNAMODB_READ_TIMEOUT", "10"))
    DYNAMODB_MAX_ATTEMPTS = int(os.getenv("DYNAMODB_MAX_ATTEMPTS", "3"))

    USERS_TABLE = os.getenv("USERS_TABLE", "FoodDelivery_Users")
    RESTAURANTS_TABLE = os.getenv("RESTAURANTS_TABLE", "FoodDelivery_Restaurants")
    MENUS_TABLE = os.getenv("MENUS_TABLE", "FoodDelivery_Menus")
    ORDERS_TABLE = os.getenv("ORDERS_TABLE", "FoodDelivery_Orders")
    DELIVERIES_TABLE = os.getenv("DELIVERIES_TABLE", "FoodDelivery_Deliveries")
    CARTS_TABLE = os.getenv("CARTS_TABLE", "FoodDelivery_Carts")
    NOTIFICATIONS_TABLE = os.getenv("NOTIFICATIONS_TABLE", "FoodDelivery_Notifications")
    AUDIT_LOGS_TABLE = os.getenv("AUDIT_LOGS_TABLE", "FoodDelivery_AuditLogs")

    # Configurable Checkout Pricing Defaults
    DEFAULT_DELIVERY_FEE = float(os.getenv("DEFAULT_DELIVERY_FEE", "35.0"))
    DEFAULT_TAX_RATE = float(os.getenv("DEFAULT_TAX_RATE", "0.0"))

    # AWS SNS Configuration
    SNS_ENABLED = os.getenv("SNS_ENABLED", "false").lower() == "true"
    SNS_TOPIC_ARN = os.getenv("SNS_TOPIC_ARN") or None
    SNS_ORDER_TOPIC_ARN = os.getenv("SNS_ORDER_TOPIC_ARN") or None
    SNS_DELIVERY_TOPIC_ARN = os.getenv("SNS_DELIVERY_TOPIC_ARN") or None
    SNS_MAX_RETRIES = int(os.getenv("SNS_MAX_RETRIES", "3"))
    SNS_RETRY_BASE_DELAY = float(os.getenv("SNS_RETRY_BASE_DELAY", "0.2"))

    # Real Payment Gateway Configuration (Razorpay — UPI Collect / Cards / NetBanking)
    PAYMENT_GATEWAY = os.getenv("PAYMENT_GATEWAY", "razorpay")
    RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "").strip()
    RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
    RAZORPAY_WEBHOOK_SECRET = os.getenv("RAZORPAY_WEBHOOK_SECRET", "").strip()
    PLATFORM_MERCHANT_NAME = os.getenv("PLATFORM_MERCHANT_NAME", "CraveCloud")
    PLATFORM_COMMISSION_RATE = float(os.getenv("PLATFORM_COMMISSION_RATE", "0.15"))

    JSON_SORT_KEYS = False


class DevelopmentConfig(BaseConfig):
    ENV_NAME = "development"
    DEBUG = True
    TESTING = False
    JWT_COOKIE_SECURE = False


class TestingConfig(BaseConfig):
    ENV_NAME = "testing"
    DEBUG = False
    TESTING = True
    RATELIMIT_ENABLED = False
    JWT_COOKIE_SECURE = False
    DYNAMODB_ENDPOINT_URL = None


class ProductionConfig(BaseConfig):
    ENV_NAME = "production"
    DEBUG = False
    TESTING = False
    DYNAMODB_ENDPOINT_URL = None
    JWT_COOKIE_SECURE = os.getenv("JWT_COOKIE_SECURE", "true").lower() == "true"


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def validate_production_config(config_mapping):
    """Return a list of configuration issues if unsafe defaults remain in production."""
    issues = []
    insecure_placeholders = {
        "",
        "dev-secret-key-change-me",
        "dev-jwt-secret-change-me",
        "dev-only-secret-key-not-for-production",
        "dev-only-jwt-secret-key-not-for-production",
        "replace-with-unique-48-char-random-secret",
        "replace-with-different-48-char-random-secret",
        "change-this-to-a-secure-random-string-in-production",
        "change-this-to-a-separate-strong-jwt-secret",
    }
    secret_key = str(config_mapping.get("SECRET_KEY", "")).strip()
    jwt_secret = str(config_mapping.get("JWT_SECRET_KEY", "")).strip()
    if secret_key in insecure_placeholders or len(secret_key) < 32:
        issues.append("SECRET_KEY must be a unique random secret (>= 32 chars) in production.")
    if jwt_secret in insecure_placeholders or len(jwt_secret) < 32:
        issues.append("JWT_SECRET_KEY must be a unique random secret (>= 32 chars) in production.")
    if secret_key and jwt_secret and secret_key == jwt_secret:
        issues.append("SECRET_KEY and JWT_SECRET_KEY should be distinct secrets.")
    cors_origins = config_mapping.get("CORS_ORIGINS") or []
    if "*" in cors_origins:
        issues.append("CORS_ORIGINS must not contain wildcard '*' in production.")
    return issues


def get_config(config_name=None):
    env_name = (
        config_name or os.getenv("APP_ENV") or os.getenv("FLASK_ENV") or "development"
    ).lower()
    return CONFIG_MAP.get(env_name, DevelopmentConfig)
