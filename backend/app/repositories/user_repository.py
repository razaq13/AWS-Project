from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError
from flask import current_app
from app.aws.dynamodb import (
    decode_cursor,
    encode_cursor,
    from_dynamodb,
    get_dynamodb_client,
    get_table,
    serialize_item,
    to_dynamodb,
    translate_dynamodb_error,
)

EMAIL_SENTINEL_PREFIX = "EMAIL#"


class UserRepository:
    """DynamoDB repository for FoodDelivery_Users."""

    @staticmethod
    def sanitize(user):
        if not user:
            return None
        return {k: v for k, v in user.items() if k != "password_hash"}

    @staticmethod
    def _table():
        return get_table("USERS_TABLE")

    @staticmethod
    def get_by_id(user_id):
        if not user_id or str(user_id).startswith(EMAIL_SENTINEL_PREFIX):
            return None
        try:
            resp = UserRepository._table().get_item(Key={"user_id": user_id})
            item = resp.get("Item")
            return from_dynamodb(item) if item else None
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="UserRepository.get_by_id")

    @staticmethod
    def get_by_email(email):
        normalized = (email or "").strip().lower()
        if not normalized:
            return None
        try:
            resp = UserRepository._table().query(
                IndexName="email-index",
                KeyConditionExpression=Key("email").eq(normalized),
                Limit=1,
            )
            items = resp.get("Items", [])
            return from_dynamodb(items[0]) if items else None
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="UserRepository.get_by_email")

    @staticmethod
    def create_unique_user(user_data):
        """Atomically reserve email sentinel and insert user via DynamoDB transaction."""
        users_table = current_app.config["USERS_TABLE"]
        email = user_data["email"].strip().lower()
        sentinel_item = {
            "user_id": f"{EMAIL_SENTINEL_PREFIX}{email}",
            "target_user_id": user_data["user_id"],
            "created_at": user_data["created_at"],
        }
        try:
            get_dynamodb_client().transact_write_items(
                TransactItems=[
                    {
                        "Put": {
                            "TableName": users_table,
                            "Item": serialize_item(sentinel_item),
                            "ConditionExpression": "attribute_not_exists(user_id)",
                        }
                    },
                    {
                        "Put": {
                            "TableName": users_table,
                            "Item": serialize_item(user_data),
                            "ConditionExpression": "attribute_not_exists(user_id)",
                        }
                    },
                ]
            )
            return user_data
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="UserRepository.create_unique_user",
                conflict_message="An account with this email already exists.",
            )

    @staticmethod
    def create_restaurant_owner(user_data, restaurant_data):
        """Atomically create email lock, owner user, and restaurant in one transaction."""
        users_table = current_app.config["USERS_TABLE"]
        restaurants_table = current_app.config["RESTAURANTS_TABLE"]
        email = user_data["email"].strip().lower()
        sentinel_item = {
            "user_id": f"{EMAIL_SENTINEL_PREFIX}{email}",
            "target_user_id": user_data["user_id"],
            "created_at": user_data["created_at"],
        }
        restaurant_record = {
            **restaurant_data,
            "entity_type": "RESTAURANT",
            "cuisine_lower": restaurant_data.get("cuisine", "").strip().lower(),
        }
        try:
            get_dynamodb_client().transact_write_items(
                TransactItems=[
                    {
                        "Put": {
                            "TableName": users_table,
                            "Item": serialize_item(sentinel_item),
                            "ConditionExpression": "attribute_not_exists(user_id)",
                        }
                    },
                    {
                        "Put": {
                            "TableName": users_table,
                            "Item": serialize_item(user_data),
                            "ConditionExpression": "attribute_not_exists(user_id)",
                        }
                    },
                    {
                        "Put": {
                            "TableName": restaurants_table,
                            "Item": serialize_item(restaurant_record),
                            "ConditionExpression": "attribute_not_exists(restaurant_id)",
                        }
                    },
                ]
            )
            return user_data, restaurant_record
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="UserRepository.create_restaurant_owner",
                conflict_message="An account with this email already exists.",
            )

    @staticmethod
    def update(user_id, updates):
        if not updates:
            return UserRepository.get_by_id(user_id)
        cleaned = to_dynamodb(updates)
        expr_names = {}
        expr_values = {}
        set_clauses = []
        for idx, (key, val) in enumerate(cleaned.items()):
            nk = f"#k{idx}"
            vk = f":v{idx}"
            expr_names[nk] = key
            expr_values[vk] = val
            set_clauses.append(f"{nk} = {vk}")

        try:
            resp = UserRepository._table().update_item(
                Key={"user_id": user_id},
                UpdateExpression="SET " + ", ".join(set_clauses),
                ConditionExpression="attribute_exists(user_id)",
                ExpressionAttributeNames=expr_names,
                ExpressionAttributeValues=expr_values,
                ReturnValues="ALL_NEW",
            )
            return from_dynamodb(resp.get("Attributes"))
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="UserRepository.update",
                conflict_message="User account does not exist.",
            )

    @staticmethod
    def list_by_role(role, start_iso=None, end_iso=None, limit=20, cursor=None):
        key_cond = Key("role").eq(role.strip().upper())
        if start_iso and end_iso:
            key_cond = key_cond & Key("created_at").between(start_iso, end_iso)
        query_kwargs = {
            "IndexName": "role-index",
            "KeyConditionExpression": key_cond,
            "Limit": max(1, min(int(limit), 100)),
            "ScanIndexForward": False,
        }
        start_key = decode_cursor(cursor)
        if start_key:
            query_kwargs["ExclusiveStartKey"] = start_key

        try:
            resp = UserRepository._table().query(**query_kwargs)
            items = [UserRepository.sanitize(from_dynamodb(i)) for i in resp.get("Items", [])]
            next_cursor = encode_cursor(resp.get("LastEvaluatedKey"))
            return {
                "items": items,
                "next_cursor": next_cursor,
                "has_more": next_cursor is not None,
            }
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="UserRepository.list_by_role")
