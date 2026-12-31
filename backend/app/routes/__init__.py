from app.routes.admin_routes import admin_bp
from app.routes.analytics_routes import analytics_bp
from app.routes.auth_routes import auth_bp
from app.routes.cart_routes import cart_bp
from app.routes.checkout_routes import checkout_bp
from app.routes.health_routes import health_bp
from app.routes.user_routes import user_bp
from app.routes.restaurant_routes import owner_restaurant_bp, restaurant_bp
from app.routes.menu_routes import menu_bp
from app.routes.order_routes import order_bp
from app.routes.delivery_routes import delivery_bp, partner_delivery_bp
from app.routes.notification_routes import notification_bp
from app.routes.payment_routes import payment_bp


def register_blueprints(app):
    """Register all API blueprints on the Flask application."""
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(restaurant_bp)
    app.register_blueprint(owner_restaurant_bp)
    app.register_blueprint(menu_bp)
    app.register_blueprint(cart_bp)
    app.register_blueprint(checkout_bp)
    app.register_blueprint(order_bp)
    app.register_blueprint(payment_bp)
    app.register_blueprint(delivery_bp)
    app.register_blueprint(partner_delivery_bp)
    app.register_blueprint(notification_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(analytics_bp)
