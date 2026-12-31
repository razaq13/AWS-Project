import logging
import uuid
from datetime import datetime, timezone
from app.aws.sns_client import SnsClient
from app.repositories.notification_repository import (
    OUTBOX_PREFIX,
    NotificationRepository,
)
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.utils.exceptions import ConflictError, ForbiddenError, NotFoundError

logger = logging.getLogger(__name__)

DEFAULT_NOTIFICATION_PREFERENCES = {
    "enabled": True,
    "order_updates": True,
    "delivery_updates": True,
}


def _utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get_user_prefs(user_id):
    if not user_id:
        return dict(DEFAULT_NOTIFICATION_PREFERENCES)
    user = UserRepository.get_by_id(user_id)
    stored = (user or {}).get("notification_preferences") or {}
    return {**DEFAULT_NOTIFICATION_PREFERENCES, **stored}


def _should_notify_user(user_id, category="order_updates"):
    prefs = _get_user_prefs(user_id)
    return bool(prefs.get("enabled", True) and prefs.get(category, True))


class NotificationService:
    """
    Platform notification orchestrator backed by DynamoDB transactional outbox
    and AWS SNS topic publishing.
    """

    @staticmethod
    def list_notifications(user_id, unread_only=False, limit=20, cursor=None):
        page = NotificationRepository.list_by_user(
            user_id=user_id,
            unread_only=unread_only,
            limit=limit,
            cursor=cursor,
        )
        unread_count = NotificationRepository.count_unread(user_id)
        return {
            **page,
            "unread_count": unread_count,
        }

    @staticmethod
    def get_unread_count(user_id):
        return NotificationRepository.count_unread(user_id)

    @staticmethod
    def mark_as_read(notification_id, user_id):
        existing = NotificationRepository.get_by_id(notification_id)
        if not existing:
            raise NotFoundError(f"Notification '{notification_id}' not found")
        if existing.get("user_id") != user_id:
            raise ForbiddenError("You do not have permission to access this notification.")
        if existing.get("is_read"):
            return existing
        return NotificationRepository.mark_as_read(
            notification_id=notification_id,
            user_id=user_id,
            read_at=_utc_now(),
        )

    @staticmethod
    def mark_all_as_read(user_id):
        updated = NotificationRepository.mark_all_as_read(
            user_id=user_id,
            read_at=_utc_now(),
        )
        return {"marked_read": updated, "unread_count": 0}

    @staticmethod
    def get_preferences(user_id):
        user = UserRepository.get_by_id(user_id)
        if not user:
            raise NotFoundError("User not found.")
        return {**DEFAULT_NOTIFICATION_PREFERENCES, **(user.get("notification_preferences") or {})}

    @staticmethod
    def update_preferences(user_id, validated_data):
        current = NotificationService.get_preferences(user_id)
        updated_prefs = {
            **current,
            **{k: bool(v) for k, v in validated_data.items()},
        }
        UserRepository.update(
            user_id,
            {
                "notification_preferences": updated_prefs,
                "updated_at": _utc_now(),
            },
        )
        return updated_prefs

    @staticmethod
    def publish_placeholder(validated_data):
        now = _utc_now()
        user_id = validated_data.get("user_id", "cust-demo-001")
        record = {
            "notification_id": f"NOTIF-{uuid.uuid4().hex[:8].upper()}",
            "user_id": user_id,
            "event_type": "TEST_NOTIFICATION",
            "title": validated_data["title"].strip(),
            "message": validated_data["message"].strip(),
            "channel": "DEVELOPMENT_PLACEHOLDER",
            "is_read": False,
            "read_at": None,
            "created_at": now,
        }
        created = NotificationRepository.create_notification(record)
        return created

    @staticmethod
    def emit_event(event_type, order_id, recipients, sns_metadata=None, event_id=None, category="order_updates"):
        """
        Record an idempotent outbox event + recipient in-app notifications in DynamoDB,
        then publish safe non-PII metadata to AWS SNS without aborting caller workflows.
        """
        now = _utc_now()
        resolved_event_id = event_id or f"{event_type}#{order_id}#{uuid.uuid4().hex[:8]}"
        outbox_id = f"{OUTBOX_PREFIX}{resolved_event_id}"

        sns_payload = {
            "event_id": resolved_event_id,
            "event_type": event_type,
            "order_id": order_id,
            "timestamp": now,
            **(sns_metadata or {}),
        }

        notification_items = []
        for recipient in recipients or []:
            uid = recipient.get("user_id")
            if not uid or not _should_notify_user(uid, category=category):
                continue
            notification_items.append(
                {
                    "notification_id": f"NOTIF-{uuid.uuid4().hex[:10].upper()}",
                    "user_id": uid,
                    "event_id": resolved_event_id,
                    "event_type": event_type,
                    "order_id": order_id,
                    "title": recipient["title"],
                    "message": recipient["message"],
                    "channel": "IN_APP",
                    "is_read": False,
                    "read_at": None,
                    "created_at": now,
                }
            )

        outbox_record = {
            "notification_id": outbox_id,
            "event_id": resolved_event_id,
            "event_type": event_type,
            "order_id": order_id,
            "outbox_status": "PENDING",
            "payload": sns_payload,
            "attempts": 0,
            "sns_message_id": None,
            "last_error": None,
            "created_at": now,
            "updated_at": now,
        }

        try:
            NotificationRepository.record_outbox_and_notifications(
                outbox_record=outbox_record,
                notification_items=notification_items,
            )
        except ConflictError:
            logger.info(
                "Duplicate notification event skipped event_id=%s event_type=%s",
                resolved_event_id,
                event_type,
            )
            return {
                "event_id": resolved_event_id,
                "duplicate_skipped": True,
                "sns": {"status": "SKIPPED_DUPLICATE"},
                "notifications_created": 0,
            }
        except Exception as exc:
            logger.error(
                "Failed to persist notification outbox event_id=%s err=%s",
                resolved_event_id,
                exc,
            )
            return {
                "event_id": resolved_event_id,
                "duplicate_skipped": False,
                "sns": {"status": "OUTBOX_WRITE_FAILED", "error": str(exc)},
                "notifications_created": 0,
            }

        sns_result = NotificationService._publish_and_update_outbox(
            outbox_id=outbox_id,
            sns_payload=sns_payload,
            prior_attempts=0,
        )
        return {
            "event_id": resolved_event_id,
            "duplicate_skipped": False,
            "sns": sns_result,
            "notifications_created": len(notification_items),
        }

    @staticmethod
    def _publish_and_update_outbox(outbox_id, sns_payload, prior_attempts=0):
        subject = f"{sns_payload.get('event_type', 'EVENT')} - {sns_payload.get('order_id', '')}"
        try:
            result = SnsClient.publish_event(sns_payload, subject=subject)
        except Exception as exc:
            logger.error("Unexpected SNS error for outbox=%s: %s", outbox_id, exc)
            result = {
                "status": "FAILED",
                "message_id": None,
                "attempts": 1,
                "error": str(exc),
            }

        now = _utc_now()
        updates = {
            "outbox_status": result["status"],
            "attempts": int(prior_attempts) + int(result.get("attempts", 0)),
            "updated_at": now,
        }
        if result.get("message_id"):
            updates["sns_message_id"] = result["message_id"]
            updates["published_at"] = now
        if result.get("error"):
            updates["last_error"] = str(result["error"])[:500]
        else:
            updates["last_error"] = ""

        try:
            NotificationRepository.update_outbox_status(outbox_id, updates)
        except Exception as exc:
            logger.error("Failed updating outbox status %s: %s", outbox_id, exc)

        return result

    @staticmethod
    def retry_outbox_events(limit=25):
        """Retry FAILED or stuck PENDING outbox events without duplicating in-app items."""
        failed = NotificationRepository.list_outbox_by_status("FAILED", limit=limit)
        pending = NotificationRepository.list_outbox_by_status("PENDING", limit=limit)
        candidates = (failed + pending)[:limit]

        results = []
        for entry in candidates:
            outbox_id = entry["notification_id"]
            payload = entry.get("payload") or {}
            res = NotificationService._publish_and_update_outbox(
                outbox_id=outbox_id,
                sns_payload=payload,
                prior_attempts=entry.get("attempts", 0),
            )
            results.append(
                {
                    "event_id": entry.get("event_id"),
                    "status": res["status"],
                    "message_id": res.get("message_id"),
                }
            )
        return {"processed": len(results), "results": results}

    # --- Domain Event Helpers ---

    @staticmethod
    def _restaurant_owner_id(order):
        rest_id = order.get("restaurant_id")
        if not rest_id:
            return None
        rest = RestaurantRepository.get_by_id(rest_id)
        return rest.get("owner_id") if rest else None

    @staticmethod
    def emit_order_placed(order):
        owner_id = NotificationService._restaurant_owner_id(order)
        rest_name = order.get("restaurant_name") or "the restaurant"
        recipients = [
            {
                "user_id": order["customer_id"],
                "title": "Order Placed Successfully",
                "message": f"Your order {order['order_id']} at {rest_name} has been placed and is awaiting confirmation.",
            }
        ]
        if owner_id:
            recipients.append(
                {
                    "user_id": owner_id,
                    "title": "New Customer Order Received",
                    "message": f"Order {order['order_id']} ({len(order.get('items', []))} item(s)) is waiting for acceptance.",
                }
            )
        return NotificationService.emit_event(
            event_type="ORDER_PLACED",
            order_id=order["order_id"],
            recipients=recipients,
            sns_metadata={
                "customer_id": order.get("customer_id"),
                "restaurant_id": order.get("restaurant_id"),
                "status": order.get("order_status"),
            },
            event_id=f"ORDER_PLACED#{order['order_id']}",
            category="order_updates",
        )

    @staticmethod
    def emit_order_accepted(order):
        rest_name = order.get("restaurant_name") or "The restaurant"
        return NotificationService.emit_event(
            event_type="ORDER_ACCEPTED",
            order_id=order["order_id"],
            recipients=[
                {
                    "user_id": order["customer_id"],
                    "title": "Order Accepted",
                    "message": f"{rest_name} accepted your order {order['order_id']}.",
                }
            ],
            sns_metadata={
                "customer_id": order.get("customer_id"),
                "restaurant_id": order.get("restaurant_id"),
                "status": order.get("order_status"),
            },
            event_id=f"ORDER_ACCEPTED#{order['order_id']}",
            category="order_updates",
        )

    @staticmethod
    def emit_order_rejected(order):
        rest_name = order.get("restaurant_name") or "The restaurant"
        return NotificationService.emit_event(
            event_type="ORDER_REJECTED",
            order_id=order["order_id"],
            recipients=[
                {
                    "user_id": order["customer_id"],
                    "title": "Order Rejected",
                    "message": f"{rest_name} could not fulfill order {order['order_id']}.",
                }
            ],
            sns_metadata={
                "customer_id": order.get("customer_id"),
                "restaurant_id": order.get("restaurant_id"),
                "status": order.get("order_status"),
            },
            event_id=f"ORDER_REJECTED#{order['order_id']}",
            category="order_updates",
        )

    @staticmethod
    def emit_order_cancelled(order):
        owner_id = NotificationService._restaurant_owner_id(order)
        recipients = [
            {
                "user_id": order["customer_id"],
                "title": "Order Cancelled",
                "message": f"Order {order['order_id']} has been cancelled.",
            }
        ]
        if owner_id:
            recipients.append(
                {
                    "user_id": owner_id,
                    "title": "Order Cancelled by Customer",
                    "message": f"Order {order['order_id']} was cancelled before preparation.",
                }
            )
        return NotificationService.emit_event(
            event_type="ORDER_CANCELLED",
            order_id=order["order_id"],
            recipients=recipients,
            sns_metadata={
                "customer_id": order.get("customer_id"),
                "restaurant_id": order.get("restaurant_id"),
                "status": order.get("order_status"),
            },
            event_id=f"ORDER_CANCELLED#{order['order_id']}",
            category="order_updates",
        )

    @staticmethod
    def emit_order_ready(order):
        return NotificationService.emit_event(
            event_type="ORDER_READY",
            order_id=order["order_id"],
            recipients=[
                {
                    "user_id": order["customer_id"],
                    "title": "Food Ready for Pickup",
                    "message": f"Your order {order['order_id']} is freshly packed and ready for pickup.",
                }
            ],
            sns_metadata={
                "customer_id": order.get("customer_id"),
                "restaurant_id": order.get("restaurant_id"),
                "status": order.get("order_status"),
            },
            event_id=f"ORDER_READY#{order['order_id']}",
            category="order_updates",
        )

    @staticmethod
    def emit_delivery_assigned(order, delivery):
        owner_id = NotificationService._restaurant_owner_id(order)
        partner_id = delivery.get("delivery_partner_id")
        recipients = [
            {
                "user_id": order["customer_id"],
                "title": "Delivery Partner Assigned",
                "message": f"A delivery partner has been assigned to your order {order['order_id']}.",
            }
        ]
        if owner_id:
            recipients.append(
                {
                    "user_id": owner_id,
                    "title": "Courier Assigned for Pickup",
                    "message": f"A delivery partner has claimed order {order['order_id']} for pickup.",
                }
            )
        if partner_id:
            recipients.append(
                {
                    "user_id": partner_id,
                    "title": "Delivery Assignment Confirmed",
                    "message": f"You are assigned to deliver order {order['order_id']}.",
                }
            )
        return NotificationService.emit_event(
            event_type="DELIVERY_ASSIGNED",
            order_id=order["order_id"],
            recipients=recipients,
            sns_metadata={
                "customer_id": order.get("customer_id"),
                "restaurant_id": order.get("restaurant_id"),
                "delivery_partner_id": partner_id,
                "delivery_id": delivery.get("delivery_id"),
                "status": "ASSIGNED",
            },
            event_id=f"DELIVERY_ASSIGNED#{order['order_id']}#{delivery.get('delivery_id')}",
            category="delivery_updates",
        )

    @staticmethod
    def emit_order_picked_up(order, delivery):
        owner_id = NotificationService._restaurant_owner_id(order)
        recipients = [
            {
                "user_id": order["customer_id"],
                "title": "Order Picked Up",
                "message": f"Your order {order['order_id']} has been picked up from the restaurant.",
            }
        ]
        if owner_id:
            recipients.append(
                {
                    "user_id": owner_id,
                    "title": "Order Picked Up by Courier",
                    "message": f"Order {order['order_id']} has been picked up by the delivery partner.",
                }
            )
        return NotificationService.emit_event(
            event_type="ORDER_PICKED_UP",
            order_id=order["order_id"],
            recipients=recipients,
            sns_metadata={
                "customer_id": order.get("customer_id"),
                "restaurant_id": order.get("restaurant_id"),
                "delivery_partner_id": delivery.get("delivery_partner_id"),
                "status": "PICKED_UP",
            },
            event_id=f"ORDER_PICKED_UP#{order['order_id']}#{delivery.get('delivery_id')}",
            category="delivery_updates",
        )

    @staticmethod
    def emit_order_in_transit(order, delivery):
        return NotificationService.emit_event(
            event_type="ORDER_IN_TRANSIT",
            order_id=order["order_id"],
            recipients=[
                {
                    "user_id": order["customer_id"],
                    "title": "Order Is On the Way",
                    "message": f"Your order {order['order_id']} is in transit to your delivery address.",
                }
            ],
            sns_metadata={
                "customer_id": order.get("customer_id"),
                "restaurant_id": order.get("restaurant_id"),
                "delivery_partner_id": delivery.get("delivery_partner_id"),
                "status": delivery.get("delivery_status"),
            },
            event_id=f"ORDER_IN_TRANSIT#{order['order_id']}#{delivery.get('delivery_id')}",
            category="delivery_updates",
        )

    @staticmethod
    def emit_order_delivered(order, delivery):
        owner_id = NotificationService._restaurant_owner_id(order)
        recipients = [
            {
                "user_id": order["customer_id"],
                "title": "Order Delivered",
                "message": f"Your order {order['order_id']} has been delivered. Enjoy your meal!",
            }
        ]
        if owner_id:
            recipients.append(
                {
                    "user_id": owner_id,
                    "title": "Order Delivered",
                    "message": f"Order {order['order_id']} has been delivered to the customer.",
                }
            )
        return NotificationService.emit_event(
            event_type="ORDER_DELIVERED",
            order_id=order["order_id"],
            recipients=recipients,
            sns_metadata={
                "customer_id": order.get("customer_id"),
                "restaurant_id": order.get("restaurant_id"),
                "delivery_partner_id": delivery.get("delivery_partner_id"),
                "status": "DELIVERED",
            },
            event_id=f"ORDER_DELIVERED#{order['order_id']}#{delivery.get('delivery_id')}",
            category="delivery_updates",
        )
