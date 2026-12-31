from functools import wraps
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from app.repositories.user_repository import UserRepository
from app.utils.exceptions import ForbiddenError, UnauthorizedError


def get_authenticated_user():
    """Load and validate the current authenticated user from DynamoDB via JWT identity."""
    user_id = get_jwt_identity()
    user = UserRepository.get_by_id(user_id)
    if not user or user.get("account_status", "ACTIVE") != "ACTIVE":
        raise UnauthorizedError("Authenticated user account is unavailable.")
    return user


def role_required(*allowed_roles):
    """Require a valid JWT and verify the server-side user role matches allowed_roles."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_authenticated_user()
            if allowed_roles and user.get("role") not in allowed_roles:
                raise ForbiddenError(
                    "You do not have permission to access this resource."
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator
