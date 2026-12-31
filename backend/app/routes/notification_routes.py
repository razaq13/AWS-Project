from flask import Blueprint, request
from flask_jwt_extended import jwt_required
from app.middleware.auth_middleware import get_authenticated_user
from app.services.notification_service import NotificationService
from app.utils.exceptions import ForbiddenError
from app.utils.responses import success_response
from app.utils.validators import (
    NotificationPreferencesSchema,
    NotificationTestSchema,
    validate_payload,
)

notification_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


def _parse_limit(raw_val, default=20):
    try:
        return int(raw_val if raw_val is not None else default)
    except (TypeError, ValueError):
        return default


@notification_bp.get("")
@jwt_required()
def list_notifications():
    current_user = get_authenticated_user()
    requested_user_id = request.args.get("user_id")
    if requested_user_id and requested_user_id != current_user["user_id"]:
        raise ForbiddenError("You cannot view another user's notifications.")
    unread_only = str(request.args.get("unread_only", "false")).lower() == "true"
    limit = _parse_limit(request.args.get("limit"), 20)
    cursor = request.args.get("cursor")
    result = NotificationService.list_notifications(
        user_id=current_user["user_id"],
        unread_only=unread_only,
        limit=limit,
        cursor=cursor,
    )
    items = result["items"]
    return success_response(
        data={
            "notifications": items,
            "count": len(items),
            "unread_count": result["unread_count"],
            "next_cursor": result["next_cursor"],
            "has_more": result["has_more"],
        },
        message="Notifications retrieved successfully",
    )


@notification_bp.get("/unread-count")
@jwt_required()
def get_unread_count():
    current_user = get_authenticated_user()
    count = NotificationService.get_unread_count(current_user["user_id"])
    return success_response(
        data={"unread_count": count},
        message="Unread notification count retrieved successfully",
    )


@notification_bp.patch("/<notification_id>/read")
@jwt_required()
def mark_notification_read(notification_id):
    current_user = get_authenticated_user()
    updated = NotificationService.mark_as_read(
        notification_id=notification_id,
        user_id=current_user["user_id"],
    )
    return success_response(
        data={"notification": updated},
        message="Notification marked as read",
    )


@notification_bp.patch("/read-all")
@jwt_required()
def mark_all_notifications_read():
    current_user = get_authenticated_user()
    result = NotificationService.mark_all_as_read(current_user["user_id"])
    return success_response(
        data=result,
        message="All notifications marked as read",
    )


@notification_bp.get("/preferences")
@jwt_required()
def get_notification_preferences():
    current_user = get_authenticated_user()
    prefs = NotificationService.get_preferences(current_user["user_id"])
    return success_response(
        data={"preferences": prefs},
        message="Notification preferences retrieved successfully",
    )


@notification_bp.put("/preferences")
@jwt_required()
def update_notification_preferences():
    current_user = get_authenticated_user()
    validated = validate_payload(
        NotificationPreferencesSchema, request.get_json(silent=True) or {}
    )
    prefs = NotificationService.update_preferences(
        user_id=current_user["user_id"],
        validated_data=validated,
    )
    return success_response(
        data={"preferences": prefs},
        message="Notification preferences updated successfully",
    )


@notification_bp.post("/test")
@jwt_required()
def send_test_notification():
    current_user = get_authenticated_user()
    validated = validate_payload(
        NotificationTestSchema, request.get_json(silent=True) or {}
    )
    validated["user_id"] = current_user["user_id"]
    created = NotificationService.publish_placeholder(validated)
    return success_response(
        data={"notification": created},
        message="Test notification recorded successfully",
        status_code=201,
    )
