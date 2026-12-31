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


class RestaurantRepository:
    """DynamoDB repository for FoodDelivery_Restaurants."""

    @staticmethod
    def _table():
        return get_table("RESTAURANTS_TABLE")

    @staticmethod
    def get_by_id(restaurant_id):
        try:
            resp = RestaurantRepository._table().get_item(
                Key={"restaurant_id": restaurant_id}
            )
            item = resp.get("Item")
            return from_dynamodb(item) if item else None
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="RestaurantRepository.get_by_id")

    @staticmethod
    def list_by_owner_id(owner_id):
        try:
            resp = RestaurantRepository._table().query(
                IndexName="owner-index",
                KeyConditionExpression=Key("owner_id").eq(owner_id),
                ScanIndexForward=False,
            )
            return [from_dynamodb(i) for i in resp.get("Items", [])]
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="RestaurantRepository.list_by_owner_id")

    @staticmethod
    def list_paginated(
        cuisine=None,
        search=None,
        is_open=None,
        include_suspended=False,
        limit=20,
        cursor=None,
    ):
        """Query restaurants via GSI (avoiding table Scans) with cursor pagination."""
        query_kwargs = {
            "Limit": max(1, min(int(limit), 100)),
            "ScanIndexForward": False,
        }
        if cuisine:
            query_kwargs["IndexName"] = "cuisine-index"
            query_kwargs["KeyConditionExpression"] = Key("cuisine_lower").eq(
                cuisine.strip().lower()
            )
        else:
            query_kwargs["IndexName"] = "entity-created-index"
            query_kwargs["KeyConditionExpression"] = Key("entity_type").eq("RESTAURANT")

        if is_open is not None:
            query_kwargs["FilterExpression"] = Attr("is_open").eq(bool(is_open))

        start_key = decode_cursor(cursor)
        if start_key:
            query_kwargs["ExclusiveStartKey"] = start_key

        try:
            resp = RestaurantRepository._table().query(**query_kwargs)
            items = [from_dynamodb(i) for i in resp.get("Items", [])]
            if not include_suspended:
                items = [
                    r
                    for r in items
                    if r.get("account_status", "ACTIVE") != "SUSPENDED"
                ]
            if search:
                q = search.strip().lower()
                items = [
                    r
                    for r in items
                    if q in r.get("restaurant_name", "").lower()
                    or q in r.get("description", "").lower()
                    or q in r.get("cuisine", "").lower()
                ]
            next_cursor = encode_cursor(resp.get("LastEvaluatedKey"))
            return {
                "items": items,
                "next_cursor": next_cursor,
                "has_more": next_cursor is not None,
            }
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="RestaurantRepository.list_paginated")

    @staticmethod
    def create(restaurant_data):
        record = {
            **restaurant_data,
            "entity_type": "RESTAURANT",
            "cuisine_lower": restaurant_data.get("cuisine", "").strip().lower(),
        }
        try:
            RestaurantRepository._table().put_item(
                Item=to_dynamodb(record),
                ConditionExpression="attribute_not_exists(restaurant_id)",
            )
            return record
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="RestaurantRepository.create",
                conflict_message="Restaurant already exists.",
            )

    @staticmethod
    def update(restaurant_id, updates):
        if not updates:
            return RestaurantRepository.get_by_id(restaurant_id)
        enriched = dict(updates)
        if "cuisine" in enriched:
            enriched["cuisine_lower"] = enriched["cuisine"].strip().lower()

        cleaned = to_dynamodb(enriched)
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
            resp = RestaurantRepository._table().update_item(
                Key={"restaurant_id": restaurant_id},
                UpdateExpression="SET " + ", ".join(set_clauses),
                ConditionExpression="attribute_exists(restaurant_id)",
                ExpressionAttributeNames=expr_names,
                ExpressionAttributeValues=expr_values,
                ReturnValues="ALL_NEW",
            )
            return from_dynamodb(resp.get("Attributes"))
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="RestaurantRepository.update",
                conflict_message="Restaurant not found.",
            )

    @staticmethod
    def delete(restaurant_id):
        try:
            resp = RestaurantRepository._table().delete_item(
                Key={"restaurant_id": restaurant_id},
                ConditionExpression="attribute_exists(restaurant_id)",
                ReturnValues="ALL_OLD",
            )
            deleted = resp.get("Attributes")
            return from_dynamodb(deleted) if deleted else None
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="RestaurantRepository.delete",
                conflict_message="Restaurant not found.",
            )
