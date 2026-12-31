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


class MenuRepository:
    """DynamoDB repository for FoodDelivery_Menus (PK=restaurant_id, SK=menu_id)."""

    @staticmethod
    def _table():
        return get_table("MENUS_TABLE")

    @staticmethod
    def list_by_restaurant(
        restaurant_id,
        category=None,
        search=None,
        available_only=False,
        limit=50,
        cursor=None,
    ):
        query_kwargs = {
            "KeyConditionExpression": Key("restaurant_id").eq(restaurant_id),
            "Limit": max(1, min(int(limit), 100)),
        }
        filter_expr = None
        if category:
            filter_expr = Attr("category_lower").eq(category.strip().lower())
        if available_only:
            avail_expr = Attr("availability").eq(True)
            filter_expr = avail_expr if filter_expr is None else (filter_expr & avail_expr)
        if filter_expr is not None:
            query_kwargs["FilterExpression"] = filter_expr

        start_key = decode_cursor(cursor)
        if start_key:
            query_kwargs["ExclusiveStartKey"] = start_key

        try:
            resp = MenuRepository._table().query(**query_kwargs)
            items = [from_dynamodb(i) for i in resp.get("Items", [])]
            if search:
                q = search.strip().lower()
                items = [
                    m
                    for m in items
                    if q in m.get("food_name", "").lower()
                    or q in m.get("description", "").lower()
                ]
            next_cursor = encode_cursor(resp.get("LastEvaluatedKey"))
            return {
                "items": items,
                "next_cursor": next_cursor,
                "has_more": next_cursor is not None,
            }
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="MenuRepository.list_by_restaurant")

    @staticmethod
    def get_by_id(menu_id):
        try:
            resp = MenuRepository._table().query(
                IndexName="menu-id-index",
                KeyConditionExpression=Key("menu_id").eq(menu_id),
                Limit=1,
            )
            items = resp.get("Items", [])
            return from_dynamodb(items[0]) if items else None
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="MenuRepository.get_by_id")

    @staticmethod
    def create(menu_data):
        record = {
            **menu_data,
            "category_lower": menu_data.get("category", "").strip().lower(),
        }
        try:
            MenuRepository._table().put_item(
                Item=to_dynamodb(record),
                ConditionExpression="attribute_not_exists(restaurant_id) AND attribute_not_exists(menu_id)",
            )
            return record
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="MenuRepository.create",
                conflict_message="Menu item already exists.",
            )

    @staticmethod
    def update(restaurant_id, menu_id, updates):
        if not updates:
            return MenuRepository.get_by_id(menu_id)
        enriched = dict(updates)
        if "category" in enriched:
            enriched["category_lower"] = enriched["category"].strip().lower()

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
            resp = MenuRepository._table().update_item(
                Key={"restaurant_id": restaurant_id, "menu_id": menu_id},
                UpdateExpression="SET " + ", ".join(set_clauses),
                ConditionExpression="attribute_exists(menu_id)",
                ExpressionAttributeNames=expr_names,
                ExpressionAttributeValues=expr_values,
                ReturnValues="ALL_NEW",
            )
            return from_dynamodb(resp.get("Attributes"))
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="MenuRepository.update",
                conflict_message="Menu item not found.",
            )

    @staticmethod
    def delete(restaurant_id, menu_id):
        try:
            resp = MenuRepository._table().delete_item(
                Key={"restaurant_id": restaurant_id, "menu_id": menu_id},
                ConditionExpression="attribute_exists(menu_id)",
                ReturnValues="ALL_OLD",
            )
            deleted = resp.get("Attributes")
            return from_dynamodb(deleted) if deleted else None
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="MenuRepository.delete",
                conflict_message="Menu item not found.",
            )
