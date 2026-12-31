from datetime import datetime, timezone
from app.repositories.user_repository import UserRepository
from app.utils.exceptions import ForbiddenError, NotFoundError


def _utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class UserService:
    """Business logic for authenticated user profile retrieval and updates."""

    @staticmethod
    def list_users(current_user, role=None):
        if role and role.strip().upper() == current_user.get("role"):
            return [UserRepository.sanitize(current_user)]
        raise ForbiddenError("You do not have permission to list user accounts.")

    @staticmethod
    def get_profile(current_user, requested_user_id=None):
        if requested_user_id and requested_user_id != current_user["user_id"]:
            raise ForbiddenError("You cannot access another user's profile.")
        user = UserRepository.get_by_id(current_user["user_id"])
        if not user:
            raise NotFoundError("User not found.")
        return UserRepository.sanitize(user)

    @staticmethod
    def update_profile(current_user, validated_data, raw_payload=None, requested_user_id=None):
        if requested_user_id and requested_user_id != current_user["user_id"]:
            raise ForbiddenError("You cannot modify another user's profile.")
        if raw_payload and "role" in raw_payload:
            raise ForbiddenError("Users cannot modify their own role.")
        updates = {
            k: v.strip() if isinstance(v, str) else v
            for k, v in validated_data.items()
        }
        updates["updated_at"] = _utc_now()
        updated = UserRepository.update(current_user["user_id"], updates)
        if not updated:
            raise NotFoundError("User not found.")
        return UserRepository.sanitize(updated)
