from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import BotoCoreError, ClientError
from flask import current_app
from app.aws.dynamodb import (
    decode_cursor,
    encode_cursor,
    from_dynamodb,
    get_dynamodb_client,
    get_table,
    serialize_item,
    serialize_value,
    to_dynamodb,
    translate_dynamodb_error,
)

OUTBOX_PREFIX = "OUTBOX#"


def _normalize_notification(item):
    if not item:
        return None
    if str(item.get("notification_id", "")).startswith(OUTBOX_PREFIX):
        return None
    data = from_dynamodb(item)
    data.setdefault("is_read", False)
    data.setdefault("read_at", None)
    return data


class NotificationRepository:
    """DynamoDB repository for FoodDelivery_Notifications & SNS transactional outbox."""

    @staticmethod
    def _table():
        return get_table("NOTIFICATIONS_TABLE")

    @staticmethod
    def record_outbox_and_notifications(outbox_record, notification_items):
        """
        Atomically persist an outbox event lock alongside all recipient
        in-app notification items so duplicate events never fan out twice.
        """
        table_name = current_app.config["NOTIFICATIONS_TABLE"]
        transact_items = [
            {
                "Put": {
                    "TableName": table_name,
                    "Item": serialize_item(outbox_record),
                    "ConditionExpression": "attribute_not_exists(notification_id)",
                }
            }
        ]
        for notif in notification_items:
            transact_items.append(
                {
                    "Put": {
                        "TableName": table_name,
                        "Item": serialize_item(notif),
                        "ConditionExpression": "attribute_not_exists(notification_id)",
                    }
                }
            )

        try:
            get_dynamodb_client().transact_write_items(TransactItems=transact_items)
            return {
                "outbox": outbox_record,
                "notifications": notification_items,
            }
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="NotificationRepository.record_outbox_and_notifications",
                conflict_message="Duplicate notification event already recorded.",
            )

    @staticmethod
    def create_notification(notification_data):
        try:
            NotificationRepository._table().put_item(
                Item=to_dynamodb(notification_data),
                ConditionExpression="attribute_not_exists(notification_id)",
            )
            return _normalize_notification(notification_data)
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="NotificationRepository.create_notification",
                conflict_message="Notification already exists.",
            )

    @staticmethod
    def get_by_id(notification_id):
        if not notification_id or str(notification_id).startswith(OUTBOX_PREFIX):
            return None
        try:
            resp = NotificationRepository._table().get_item(
                Key={"notification_id": notification_id}
            )
            return _normalize_notification(resp.get("Item"))
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="NotificationRepository.get_by_id")

    @staticmethod
    def get_outbox(event_id):
        outbox_id = (
            event_id
            if str(event_id).startswith(OUTBOX_PREFIX)
            else f"{OUTBOX_PREFIX}{event_id}"
        )
        try:
            resp = NotificationRepository._table().get_item(
                Key={"notification_id": outbox_id}
            )
            item = resp.get("Item")
            return from_dynamodb(item) if item else None
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="NotificationRepository.get_outbox")

    @staticmethod
    def list_by_user(user_id, unread_only=False, limit=20, cursor=None):
        query_kwargs = {
            "IndexName": "user-notifications-index",
            "KeyConditionExpression": Key("user_id").eq(user_id),
            "Limit": max(1, min(int(limit), 100)),
            "ScanIndexForward": False,
        }
        if unread_only:
            query_kwargs["FilterExpression"] = Attr("is_read").eq(False)

        start_key = decode_cursor(cursor)
        if start_key:
            query_kwargs["ExclusiveStartKey"] = start_key

        try:
            resp = NotificationRepository._table().query(**query_kwargs)
            items = [
                normalized
                for normalized in (
                    _normalize_notification(i) for i in resp.get("Items", [])
                )
                if normalized is not None
            ]
            next_cursor = encode_cursor(resp.get("LastEvaluatedKey"))
            return {
                "items": items,
                "next_cursor": next_cursor,
                "has_more": next_cursor is not None,
            }
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="NotificationRepository.list_by_user")

    @staticmethod
    def count_unread(user_id):
        try:
            resp = NotificationRepository._table().query(
                IndexName="user-notifications-index",
                KeyConditionExpression=Key("user_id").eq(user_id),
                FilterExpression=Attr("is_read").eq(False),
                Select="COUNT",
            )
            return int(resp.get("Count", 0))
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="NotificationRepository.count_unread")

    @staticmethod
    def mark_as_read(notification_id, user_id, read_at):
        try:
            resp = NotificationRepository._table().update_item(
                Key={"notification_id": notification_id},
                UpdateExpression="SET is_read = :true_val, read_at = :read_at",
                ConditionExpression="user_id = :uid",
                ExpressionAttributeValues={
                    ":true_val": True,
                    ":read_at": read_at,
                    ":uid": user_id,
                },
                ReturnValues="ALL_NEW",
            )
            return _normalize_notification(resp.get("Attributes"))
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="NotificationRepository.mark_as_read",
                conflict_message="You do not have permission to update this notification.",
            )

    @staticmethod
    def mark_all_as_read(user_id, read_at):
        unread = NotificationRepository.list_by_user(
            user_id=user_id, unread_only=True, limit=100
        )["items"]
        updated_count = 0
        for item in unread:
            NotificationRepository.mark_as_read(
                notification_id=item["notification_id"],
                user_id=user_id,
                read_at=read_at,
            )
            updated_count += 1
        return updated_count

    @staticmethod
    def list_outbox_by_status(outbox_status, limit=25):
        try:
            resp = NotificationRepository._table().query(
                IndexName="outbox-status-index",
                KeyConditionExpression=Key("outbox_status").eq(outbox_status),
                Limit=max(1, min(int(limit), 100)),
                ScanIndexForward=True,
            )
            return [from_dynamodb(i) for i in resp.get("Items", [])]
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc, operation="NotificationRepository.list_outbox_by_status"
            )

    @staticmethod
    def update_outbox_status(outbox_id, updates):
        cleaned = to_dynamodb(updates)
        names = {}
        values = {}
        clauses = []
        for idx, (k, v) in enumerate(cleaned.items()):
            nk = f"#ok{idx}"
            vk = f":ov{idx}"
            names[nk] = k
            values[vk] = v
            clauses.append(f"{nk} = {vk}")

        try:
            resp = NotificationRepository._table().update_item(
                Key={"notification_id": outbox_id},
                UpdateExpression="SET " + ", ".join(clauses),
                ConditionExpression="attribute_exists(notification_id)",
                ExpressionAttributeNames=names,
                ExpressionAttributeValues=values,
                ReturnValues="ALL_NEW",
            )
            return from_dynamodb(resp.get("Attributes"))
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc, operation="NotificationRepository.update_outbox_status"
            )
