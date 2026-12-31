from flask import Blueprint, request
from flask_jwt_extended import jwt_required
from app.middleware.auth_middleware import get_authenticated_user
from app.services.user_service import UserService
from app.utils.responses import success_response
from app.utils.validators import UserProfileUpdateSchema, validate_payload

user_bp = Blueprint("users", __name__, url_prefix="/api/users")


@user_bp.get("")
@jwt_required()
def list_users():
    current_user = get_authenticated_user()
    role = request.args.get("role")
    users = UserService.list_users(current_user=current_user, role=role)
    return success_response(
        data={"users": users, "count": len(users)},
        message="Users retrieved successfully",
    )


@user_bp.get("/profile")
@jwt_required()
def get_user_profile():
    current_user = get_authenticated_user()
    requested_user_id = request.args.get("user_id")
    user = UserService.get_profile(
        current_user=current_user, requested_user_id=requested_user_id
    )
    return success_response(data={"user": user}, message="Profile retrieved successfully")


@user_bp.put("/profile")
@jwt_required()
def update_user_profile():
    current_user = get_authenticated_user()
    requested_user_id = request.args.get("user_id")
    raw_payload = request.get_json(silent=True)
    # Reject explicit role tampering before schema validation
    if isinstance(raw_payload, dict) and "role" in raw_payload:
        UserService.update_profile(
            current_user=current_user,
            validated_data={},
            raw_payload=raw_payload,
            requested_user_id=requested_user_id,
        )
    validated = validate_payload(UserProfileUpdateSchema, raw_payload)
    updated = UserService.update_profile(
        current_user=current_user,
        validated_data=validated,
        raw_payload=raw_payload,
        requested_user_id=requested_user_id,
    )
    return success_response(data={"user": updated}, message="Profile updated successfully")
