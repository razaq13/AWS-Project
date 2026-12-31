import logging
import os
from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix
from app.config import get_config, validate_production_config
from app.extensions import cors, jwt, limiter
from app.middleware.error_handler import register_error_handlers
from app.routes import register_blueprints


def create_app(config_name=None):
    """Flask application factory."""
    app = Flask(__name__)
    app.config.from_object(get_config(config_name))

    # Sync runtime environment overrides so dynamic secrets/CORS changes apply reliably
    if os.getenv("SECRET_KEY"):
        app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")
    if os.getenv("JWT_SECRET_KEY"):
        app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY")
    cors_env = os.getenv("CORS_ALLOWED_ORIGINS") or os.getenv("CORS_ORIGINS")
    if cors_env:
        app.config["CORS_ORIGINS"] = [o.strip() for o in cors_env.split(",") if o.strip()]

    # Respect X-Forwarded-* headers from Nginx reverse proxy on EC2
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    _configure_logging(app)

    if app.config.get("ENV_NAME") == "production":
        issues = validate_production_config(app.config)
        if issues:
            for issue in issues:
                app.logger.warning("Production config check: %s", issue)
            if os.getenv("STRICT_PRODUCTION_VALIDATION", "false").lower() == "true":
                raise RuntimeError("Invalid production configuration: " + "; ".join(issues))

    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )
    jwt.init_app(app)
    limiter.init_app(app)

    register_blueprints(app)
    register_error_handlers(app)

    @app.after_request
    def _set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    return app


def _configure_logging(app):
    level_name = str(app.config.get("LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)
    if not app.logger.handlers:
        logging.basicConfig(
            level=level,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
    app.logger.setLevel(level)
