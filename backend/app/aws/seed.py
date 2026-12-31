"""
Idempotent development seed data helper for DynamoDB tables.
"""

from werkzeug.security import generate_password_hash
from app.repositories.menu_repository import MenuRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.utils.constants import (
    ROLE_CUSTOMER,
    ROLE_DELIVERY_PARTNER,
    ROLE_RESTAURANT,
)


def seed_sample_data():
    """Populate initial development/test records if they do not already exist."""
    demo_hash = generate_password_hash("DemoPass123")

    users = [
        {
            "user_id": "cust-demo-001",
            "name": "Aarav Sharma",
            "email": "aarav.customer@demo.local",
            "password_hash": demo_hash,
            "phone": "+91 98765 43210",
            "role": ROLE_CUSTOMER,
            "address": "402, Lotus Residency, Indiranagar 100ft Rd, Bengaluru",
            "account_status": "ACTIVE",
            "created_at": "2026-12-01T10:00:00Z",
            "updated_at": "2026-12-01T10:00:00Z",
        },
        {
            "user_id": "rest-owner-001",
            "name": "Meera Nair",
            "email": "meera.kitchen@demo.local",
            "password_hash": demo_hash,
            "phone": "+91 98201 11223",
            "role": ROLE_RESTAURANT,
            "address": "18, Residency Road, Bengaluru",
            "account_status": "ACTIVE",
            "created_at": "2026-12-01T10:05:00Z",
            "updated_at": "2026-12-01T10:05:00Z",
        },
        {
            "user_id": "rest-owner-002",
            "name": "Marco Rossi",
            "email": "marco.bistro@demo.local",
            "password_hash": demo_hash,
            "phone": "+91 98201 44556",
            "role": ROLE_RESTAURANT,
            "address": "74, 12th Main Rd, Indiranagar, Bengaluru",
            "account_status": "ACTIVE",
            "created_at": "2026-12-01T10:08:00Z",
            "updated_at": "2026-12-01T10:08:00Z",
        },
        {
            "user_id": "deliv-demo-001",
            "name": "Rohan Verma",
            "email": "rohan.courier@demo.local",
            "password_hash": demo_hash,
            "phone": "+91 99110 77889",
            "role": ROLE_DELIVERY_PARTNER,
            "address": "Koramangala Hub, Bengaluru",
            "account_status": "ACTIVE",
            "created_at": "2026-12-01T10:10:00Z",
            "updated_at": "2026-12-01T10:10:00Z",
        },
    ]

    for user in users:
        if not UserRepository.get_by_id(user["user_id"]):
            UserRepository.create_unique_user(user)

    restaurants = [
        {
            "restaurant_id": "rest-001",
            "owner_id": "rest-owner-001",
            "restaurant_name": "Saffron Spice Kitchen",
            "description": "Slow-cooked Hyderabadi dum biryanis, smoky kebabs, and rich North Indian curries.",
            "address": "18, Residency Road, Ashok Nagar, Bengaluru",
            "cuisine": "North Indian",
            "image_url": "https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=900&q=80",
            "is_open": True,
            "created_at": "2026-12-01T10:30:00Z",
            "updated_at": "2026-12-01T10:30:00Z",
        },
        {
            "restaurant_id": "rest-002",
            "owner_id": "rest-owner-002",
            "restaurant_name": "Napoli Woodfire Bistro",
            "description": "72-hour fermented sourdough Neapolitan pizzas blistered in a brick oven.",
            "address": "74, 12th Main Rd, Indiranagar, Bengaluru",
            "cuisine": "Pizza",
            "image_url": "https://images.unsplash.com/photo-1513104890138-7c749659a591?auto=format&fit=crop&w=900&q=80",
            "is_open": True,
            "created_at": "2026-12-02T09:00:00Z",
            "updated_at": "2026-12-02T09:00:00Z",
        },
    ]

    for rest in restaurants:
        if not RestaurantRepository.get_by_id(rest["restaurant_id"]):
            RestaurantRepository.create(rest)

    menus = [
        {
            "menu_id": "menu-001",
            "restaurant_id": "rest-001",
            "food_name": "Royal Chicken Dum Biryani",
            "description": "Long-grain basmati rice slow-cooked with saffron and tender spiced chicken.",
            "category": "Biryani",
            "price": 320.0,
            "image_url": "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=700&q=80",
            "availability": True,
            "created_at": "2026-12-01T11:00:00Z",
            "updated_at": "2026-12-01T11:00:00Z",
        },
        {
            "menu_id": "menu-002",
            "restaurant_id": "rest-001",
            "food_name": "Smoky Paneer Tikka Masala",
            "description": "Chargrilled cottage cheese simmered in rich tomato-cashew gravy.",
            "category": "North Indian",
            "price": 280.0,
            "image_url": "https://images.unsplash.com/photo-1631452180519-c014fe946bc7?auto=format&fit=crop&w=700&q=80",
            "availability": True,
            "created_at": "2026-12-01T11:05:00Z",
            "updated_at": "2026-12-01T11:05:00Z",
        },
        {
            "menu_id": "menu-005",
            "restaurant_id": "rest-002",
            "food_name": "Margherita Classica Woodfire",
            "description": "San Marzano DOP tomato sauce, buffalo mozzarella, and fresh basil.",
            "category": "Pizza",
            "price": 390.0,
            "image_url": "https://images.unsplash.com/photo-1574071318508-1cdbab80d002?auto=format&fit=crop&w=700&q=80",
            "availability": True,
            "created_at": "2026-12-02T09:15:00Z",
            "updated_at": "2026-12-02T09:15:00Z",
        },
    ]

    for item in menus:
        if not MenuRepository.get_by_id(item["menu_id"]):
            MenuRepository.create(item)

    sample_order = {
        "order_id": "ORD-1041",
        "customer_id": "cust-demo-001",
        "restaurant_id": "rest-001",
        "delivery_partner_id": None,
        "items": [
            {
                "menu_id": "menu-001",
                "food_name": "Royal Chicken Dum Biryani",
                "quantity": 2,
                "unit_price": 320.0,
                "subtotal": 640.0,
            }
        ],
        "subtotal": 640.0,
        "delivery_fee": 35.0,
        "total_amount": 675.0,
        "delivery_address": "402, Lotus Residency, Indiranagar 100ft Rd, Bengaluru",
        "order_status": "READY_FOR_PICKUP",
        "payment_method": "COD",
        "payment_status": "PENDING",
        "created_at": "2026-12-10T08:05:00Z",
        "updated_at": "2026-12-10T08:28:00Z",
    }

    if not OrderRepository.get_by_id(sample_order["order_id"]):
        OrderRepository.create(sample_order)
