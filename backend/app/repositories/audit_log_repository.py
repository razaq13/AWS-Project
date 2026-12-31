from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import BotoCoreError, ClientError
from app.aws.dynamodb import (
    decode_cursor,
    encode_cursor,
    from_dynamodb,
    get_table,
    to_dynamodb,
    translate_dynamodb_error,
)


class AuditLogRepository:
    """Append-only DynamoDB repository for FoodDelivery_AuditLogs."""

    @staticmethod
    def _table():
        return get_table("AUDIT_LOGS_TABLE")

    @staticmethod
    def record(entry):
        payload = {
            **entry,
            "entity_type": "AUDIT_LOG",
        }
        try:
            AuditLogRepository._table().put_item(
                Item=to_dynamodb(payload),
                ConditionExpression="attribute_not_exists(audit_id)",
            )
            return payload
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="AuditLogRepository.record",
                conflict_message="Duplicate audit log ID.",
            )

    @staticmethod
    def list_paginated(admin_id=None, action=None, search=None, limit=25, cursor=None):
        query_kwargs = {
            "Limit": max(1, min(int(limit), 100)),
            "ScanIndexForward": False,
        }
        if admin_id:
            query_kwargs["IndexName"] = "admin-created-index"
            query_kwargs["KeyConditionExpression"] = Key("admin_id").eq(admin_id.strip())
        else:
            query_kwargs["IndexName"] = "entity-created-index"
            query_kwargs["KeyConditionExpression"] = Key("entity_type").eq("AUDIT_LOG")

        if action:
            query_kwargs["FilterExpression"] = Attr("action").eq(action.strip().upper())

        start_key = decode_cursor(cursor)
        if start_key:
            query_kwargs["ExclusiveStartKey"] = start_key

        try:
            resp = AuditLogRepository._table().query(**query_kwargs)
            items = [from_dynamodb(i) for i in resp.get("Items", [])]
            if search:
                q = search.strip().lower()
                items = [
                    item
                    for item in items
                    if q in str(item.get("action", "")).lower()
                    or q in str(item.get("target_id", "")).lower()
                    or q in str(item.get("target_type", "")).lower()
                    or q in str(item.get("admin_id", "")).lower()
                    or q in str(item.get("admin_email", "")).lower()
                ]
            next_cursor = encode_cursor(resp.get("LastEvaluatedKey"))
            return {
                "items": items,
                "next_cursor": next_cursor,
                "has_more": next_cursor is not None,
            }
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="AuditLogRepository.list_paginated")
