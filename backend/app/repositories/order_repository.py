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

IDEMPOTENCY_PREFIX = "IDEMP#"


def _normalize_order(item):
    if not item:
        return None
    if str(item.get("order_id", "")).startswith(IDEMPOTENCY_PREFIX):
        return None
    data = from_dynamodb(item)
    data.setdefault("delivery_partner_id", None)
    data.setdefault("tax_amount", 0.0)
    return data


class OrderRepository:
    """DynamoDB repository for FoodDelivery_Orders."""

    @staticmethod
    def _table():
        return get_table("ORDERS_TABLE")

    @staticmethod
    def get_idempotency_order_id(customer_id, idempotency_key):
        if not idempotency_key:
            return None
        sentinel_key = f"{IDEMPOTENCY_PREFIX}{customer_id}#{idempotency_key.strip()}"
        try:
            resp = OrderRepository._table().get_item(Key={"order_id": sentinel_key})
            item = resp.get("Item")
            return item.get("target_order_id") if item else None
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc, operation="OrderRepository.get_idempotency_order_id"
            )

    @staticmethod
    def create(order_data):
        try:
            OrderRepository._table().put_item(
                Item=to_dynamodb(order_data),
                ConditionExpression="attribute_not_exists(order_id)",
            )
            return order_data
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="OrderRepository.create",
                conflict_message="Order already exists.",
            )

    @staticmethod
    def place_order_atomically(
        order_data,
        idempotency_key=None,
        clear_cart_customer_id=None,
    ):
        """
        Atomically create order, reserve optional idempotency key, and clear
        the customer's cart inside a single DynamoDB transaction.
        """
        orders_table = current_app.config["ORDERS_TABLE"]
        carts_table = current_app.config["CARTS_TABLE"]

        transact_items = [
            {
                "Put": {
                    "TableName": orders_table,
                    "Item": serialize_item(order_data),
                    "ConditionExpression": "attribute_not_exists(order_id)",
                }
            }
        ]

        if idempotency_key:
            sentinel = {
                "order_id": f"{IDEMPOTENCY_PREFIX}{order_data['customer_id']}#{idempotency_key.strip()}",
                "target_order_id": order_data["order_id"],
                "created_at": order_data["created_at"],
            }
            transact_items.append(
                {
                    "Put": {
                        "TableName": orders_table,
                        "Item": serialize_item(sentinel),
                        "ConditionExpression": "attribute_not_exists(order_id)",
                    }
                }
            )

        if clear_cart_customer_id:
            transact_items.append(
                {
                    "Delete": {
                        "TableName": carts_table,
                        "Key": {"customer_id": serialize_value(clear_cart_customer_id)},
                        "ConditionExpression": "attribute_exists(customer_id)",
                    }
                }
            )

        try:
            get_dynamodb_client().transact_write_items(TransactItems=transact_items)
            return order_data
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="OrderRepository.place_order_atomically",
                conflict_message="Duplicate or conflicting order request.",
            )

    @staticmethod
    def get_by_id(order_id):
        if not order_id or str(order_id).startswith(IDEMPOTENCY_PREFIX):
            return None
        try:
            resp = OrderRepository._table().get_item(Key={"order_id": order_id})
            return _normalize_order(resp.get("Item"))
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="OrderRepository.get_by_id")

    @staticmethod
    def _query_index(
        index_name,
        key_attr,
        key_val,
        status=None,
        start_iso=None,
        end_iso=None,
        limit=20,
        cursor=None,
    ):
        key_cond = Key(key_attr).eq(key_val)
        if start_iso and end_iso and index_name in {
            "customer-orders-index",
            "restaurant-orders-index",
            "delivery-partner-orders-index",
            "status-orders-index",
        }:
            key_cond = key_cond & Key("created_at").between(start_iso, end_iso)

        query_kwargs = {
            "IndexName": index_name,
            "KeyConditionExpression": key_cond,
            "Limit": max(1, min(int(limit), 100)),
            "ScanIndexForward": False,
        }
        if status:
            query_kwargs["FilterExpression"] = Attr("order_status").eq(
                status.strip().upper()
            )
        start_key = decode_cursor(cursor)
        if start_key:
            query_kwargs["ExclusiveStartKey"] = start_key

        try:
            resp = OrderRepository._table().query(**query_kwargs)
            items = [
                normalized
                for normalized in (_normalize_order(i) for i in resp.get("Items", []))
                if normalized is not None
            ]
            next_cursor = encode_cursor(resp.get("LastEvaluatedKey"))
            return {
                "items": items,
                "next_cursor": next_cursor,
                "has_more": next_cursor is not None,
            }
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation=f"OrderRepository.{index_name}")

    @staticmethod
    def list_by_customer(customer_id, status=None, limit=20, cursor=None):
        return OrderRepository._query_index(
            "customer-orders-index",
            "customer_id",
            customer_id,
            status=status,
            limit=limit,
            cursor=cursor,
        )

    @staticmethod
    def list_by_restaurant(restaurant_id, status=None, limit=20, cursor=None):
        return OrderRepository._query_index(
            "restaurant-orders-index",
            "restaurant_id",
            restaurant_id,
            status=status,
            limit=limit,
            cursor=cursor,
        )

    @staticmethod
    def list_by_delivery_partner(partner_id, status=None, limit=20, cursor=None):
        return OrderRepository._query_index(
            "delivery-partner-orders-index",
            "delivery_partner_id",
            partner_id,
            status=status,
            limit=limit,
            cursor=cursor,
        )

    @staticmethod
    def list_by_status(status, start_iso=None, end_iso=None, limit=20, cursor=None):
        return OrderRepository._query_index(
            "status-orders-index",
            "order_status",
            status.strip().upper(),
            status=None,
            start_iso=start_iso,
            end_iso=end_iso,
            limit=limit,
            cursor=cursor,
        )

    @staticmethod
    def update_status(order_id, expected_status, updates):
        cleaned = to_dynamodb(updates)
        expr_names = {"#expected_status_attr": "order_status"}
        expr_values = {":expected_status": expected_status}
        set_clauses = []
        for idx, (key, val) in enumerate(cleaned.items()):
            nk = f"#k{idx}"
            vk = f":v{idx}"
            expr_names[nk] = key
            expr_values[vk] = val
            set_clauses.append(f"{nk} = {vk}")

        try:
            resp = OrderRepository._table().update_item(
                Key={"order_id": order_id},
                UpdateExpression="SET " + ", ".join(set_clauses),
                ConditionExpression="#expected_status_attr = :expected_status",
                ExpressionAttributeNames=expr_names,
                ExpressionAttributeValues=expr_values,
                ReturnValues="ALL_NEW",
            )
            return _normalize_order(resp.get("Attributes"))
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="OrderRepository.update_status",
                conflict_message="Order status changed concurrently; please refresh and retry.",
            )
