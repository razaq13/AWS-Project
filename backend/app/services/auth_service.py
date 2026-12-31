import uuid
from datetime import datetime, timezone
from werkzeug.security import check_password_hash, generate_password_hash
from app.extensions import REVOKED_JTIS
from app.repositories.user_repository import UserRepository
from app.utils.constants import (
    ROLE_ADMIN,
    ROLE_CUSTOMER,
    ROLE_DELIVERY_PARTNER,
    ROLE_RESTAURANT,
)
from app.utils.exceptions import ConflictError, UnauthorizedError


def _utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class AuthService:
    """Authentication and role-specific registration service backed by DynamoDB."""

    @staticmethod
    def _ensure_email_available(email):
        normalized = email.strip().lower()
        if UserRepository.get_by_email(normalized):
            raise ConflictError("An account with this email already exists.")
        return normalized

    @staticmethod
    def register_customer(validated_data):
        email = AuthService._ensure_email_available(validated_data["email"])
        now = _utc_now()
        user = {
            "user_id": f"cust-{uuid.uuid4().hex[:8]}",
            "name": validated_data["name"].strip(),
            "email": email,
            "password_hash": generate_password_hash(validated_data["password"]),
            "phone": validated_data["phone"].strip(),
            "role": ROLE_CUSTOMER,
            "address": validated_data["address"].strip(),
            "account_status": "ACTIVE",
            "created_at": now,
            "updated_at": now,
        }
        UserRepository.create_unique_user(user)
        return UserRepository.sanitize(user)

    @staticmethod
    def provision_admin(name, email, phone, password):
        """Server-side operator provisioning only — never exposed on public HTTP routes."""
        normalized_email = AuthService._ensure_email_available(email)
        now = _utc_now()
        user = {
            "user_id": f"admin-{uuid.uuid4().hex[:8]}",
            "name": name.strip(),
            "email": normalized_email,
            "password_hash": generate_password_hash(password),
            "phone": phone.strip(),
            "role": ROLE_ADMIN,
            "address": "Platform Operations",
            "account_status": "ACTIVE",
            "created_at": now,
            "updated_at": now,
        }
        UserRepository.create_unique_user(user)
        return UserRepository.sanitize(user)

    @staticmethod
    def register_restaurant(validated_data):
        email = AuthService._ensure_email_available(validated_data["email"])
        now = _utc_now()
        user_id = f"rest-owner-{uuid.uuid4().hex[:8]}"
        user = {
            "user_id": user_id,
            "name": validated_data["owner_name"].strip(),
            "email": email,
            "password_hash": generate_password_hash(validated_data["password"]),
            "phone": validated_data["phone"].strip(),
            "role": ROLE_RESTAURANT,
            "address": validated_data["restaurant_address"].strip(),
            "account_status": "ACTIVE",
            "created_at": now,
            "updated_at": now,
        }
        restaurant = {
            "restaurant_id": f"rest-{uuid.uuid4().hex[:8]}",
            "owner_id": user_id,
            "restaurant_name": validated_data["restaurant_name"].strip(),
            "description": validated_data.get(
                "description", "Freshly prepared meals made to order."
            ).strip(),
            "address": validated_data["restaurant_address"].strip(),
            "cuisine": validated_data["cuisine"].strip(),
            "image_url": "",
            "is_open": True,
            "created_at": now,
            "updated_at": now,
        }
        _, created_restaurant = UserRepository.create_restaurant_owner(user, restaurant)
        return {
            "user": UserRepository.sanitize(user),
            "restaurant": created_restaurant,
        }

    @staticmethod
    def register_delivery(validated_data):
        email = AuthService._ensure_email_available(validated_data["email"])
        now = _utc_now()
        user = {
            "user_id": f"deliv-{uuid.uuid4().hex[:8]}",
            "name": validated_data["name"].strip(),
            "email": email,
            "password_hash": generate_password_hash(validated_data["password"]),
            "phone": validated_data["phone"].strip(),
            "role": ROLE_DELIVERY_PARTNER,
            "address": validated_data["address"].strip(),
            "account_status": "ACTIVE",
            "created_at": now,
            "updated_at": now,
        }
        UserRepository.create_unique_user(user)
        return UserRepository.sanitize(user)

    @staticmethod
    def provision_admin(name, email, phone, password):
        """Server-side operator provisioning only — never exposed on public HTTP routes."""
        normalized_email = AuthService._ensure_email_available(email)
        now = _utc_now()
        user = {
            "user_id": f"admin-{uuid.uuid4().hex[:8]}",
            "name": name.strip(),
            "email": normalized_email,
            "password_hash": generate_password_hash(password),
            "phone": phone.strip(),
            "role": ROLE_ADMIN,
            "address": "Platform Operations",
            "account_status": "ACTIVE",
            "created_at": now,
            "updated_at": now,
        }
        UserRepository.create_unique_user(user)
        return UserRepository.sanitize(user)

    @staticmethod
    def authenticate(email, password):
        user = UserRepository.get_by_email(email)
        if (
            not user
            or user.get("account_status", "ACTIVE") != "ACTIVE"
            or not check_password_hash(user.get("password_hash", ""), password)
        ):
            raise UnauthorizedError("Invalid email or password.")
        return UserRepository.sanitize(user)

    @staticmethod
    def revoke_token(jti):
        if jti:
            REVOKED_JTIS.add(jti)
