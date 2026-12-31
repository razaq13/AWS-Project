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
    translate_dynamodb_error,
)


def _normalize_delivery(item):
    if not item:
        return None
    data = from_dynamodb(item)
    data.setdefault("picked_up_at", None)
    data.setdefault("in_transit_at", None)
    data.setdefault("delivered_at", None)
    data.setdefault("status_history", [])
    return data


class DeliveryRepository:
    """DynamoDB repository for FoodDelivery_Deliveries."""

    @staticmethod
    def _table():
        return get_table("DELIVERIES_TABLE")

    @staticmethod
    def get_by_id(delivery_id):
        try:
            resp = DeliveryRepository._table().get_item(Key={"delivery_id": delivery_id})
            return _normalize_delivery(resp.get("Item"))
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="DeliveryRepository.get_by_id")

    @staticmethod
    def get_by_order_id(order_id):
        try:
            resp = DeliveryRepository._table().query(
                IndexName="order-delivery-index",
                KeyConditionExpression=Key("order_id").eq(order_id),
                Limit=1,
            )
            items = resp.get("Items", [])
            return _normalize_delivery(items[0]) if items else None
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="DeliveryRepository.get_by_order_id")

    @staticmethod
    def list_by_partner(
        partner_id,
        delivery_status=None,
        order_id=None,
        start_iso=None,
        end_iso=None,
        limit=20,
        cursor=None,
    ):
        key_cond = Key("delivery_partner_id").eq(partner_id)
        if start_iso and end_iso:
            key_cond = key_cond & Key("assigned_at").between(start_iso, end_iso)
        query_kwargs = {
            "IndexName": "partner-deliveries-index",
            "KeyConditionExpression": key_cond,
            "Limit": max(1, min(int(limit), 100)),
            "ScanIndexForward": False,
        }
        filter_expr = None
        if delivery_status:
            normalized_status = delivery_status.strip().upper()
            if normalized_status == "ACTIVE":
                filter_expr = Attr("delivery_status").ne("DELIVERED")
            elif normalized_status == "COMPLETED":
                filter_expr = Attr("delivery_status").eq("DELIVERED")
            else:
                filter_expr = Attr("delivery_status").eq(normalized_status)
        if order_id:
            ord_expr = Attr("order_id").eq(order_id.strip())
            filter_expr = ord_expr if filter_expr is None else (filter_expr & ord_expr)
        if filter_expr is not None:
            query_kwargs["FilterExpression"] = filter_expr

        start_key = decode_cursor(cursor)
        if start_key:
            query_kwargs["ExclusiveStartKey"] = start_key

        try:
            resp = DeliveryRepository._table().query(**query_kwargs)
            items = [_normalize_delivery(i) for i in resp.get("Items", [])]
            next_cursor = encode_cursor(resp.get("LastEvaluatedKey"))
            return {
                "items": items,
                "next_cursor": next_cursor,
                "has_more": next_cursor is not None,
            }
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="DeliveryRepository.list_by_partner")

    @staticmethod
    def assign_delivery_and_update_order(delivery_record, order_id, partner_id, now):
        """Atomically create delivery record and claim READY_FOR_PICKUP order."""
        deliveries_table = current_app.config["DELIVERIES_TABLE"]
        orders_table = current_app.config["ORDERS_TABLE"]

        try:
            get_dynamodb_client().transact_write_items(
                TransactItems=[
                    {
                        "Put": {
                            "TableName": deliveries_table,
                            "Item": serialize_item(delivery_record),
                            "ConditionExpression": "attribute_not_exists(delivery_id)",
                        }
                    },
                    {
                        "Update": {
                            "TableName": orders_table,
                            "Key": {"order_id": serialize_value(order_id)},
                            "UpdateExpression": "SET delivery_partner_id = :pid, delivery_status = :del_status, assigned_at = :now, updated_at = :now",
                            "ConditionExpression": "order_status = :ready AND attribute_not_exists(delivery_partner_id)",
                            "ExpressionAttributeValues": {
                                ":pid": serialize_value(partner_id),
                                ":del_status": serialize_value("ASSIGNED"),
                                ":now": serialize_value(now),
                                ":ready": serialize_value("READY_FOR_PICKUP"),
                            },
                        }
                    },
                ]
            )
            return delivery_record
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="DeliveryRepository.assign_delivery_and_update_order",
                conflict_message="Order is not ready or has already been claimed by a delivery partner.",
            )

    @staticmethod
    def update_delivery_and_order_status(
        delivery_id,
        partner_id,
        expected_status,
        delivery_updates,
        order_id,
        order_updates,
    ):
        """Atomically update delivery status and sync order status via DynamoDB transaction."""
        deliveries_table = current_app.config["DELIVERIES_TABLE"]
        orders_table = current_app.config["ORDERS_TABLE"]

        del_names = {}
        del_values = {
            ":expected_status": serialize_value(expected_status),
            ":partner_id": serialize_value(partner_id),
        }
        del_clauses = []
        for idx, (k, v) in enumerate(delivery_updates.items()):
            nk = f"#dk{idx}"
            vk = f":dv{idx}"
            del_names[nk] = k
            del_values[vk] = serialize_value(v)
            del_clauses.append(f"{nk} = {vk}")

        ord_names = {}
        ord_values = {}
        ord_clauses = []
        for idx, (k, v) in enumerate(order_updates.items()):
            nk = f"#ok{idx}"
            vk = f":ov{idx}"
            ord_names[nk] = k
            ord_values[vk] = serialize_value(v)
            ord_clauses.append(f"{nk} = {vk}")

        try:
            get_dynamodb_client().transact_write_items(
                TransactItems=[
                    {
                        "Update": {
                            "TableName": deliveries_table,
                            "Key": {"delivery_id": serialize_value(delivery_id)},
                            "UpdateExpression": "SET " + ", ".join(del_clauses),
                            "ConditionExpression": "delivery_partner_id = :partner_id AND delivery_status = :expected_status",
                            "ExpressionAttributeNames": del_names,
                            "ExpressionAttributeValues": del_values,
                        }
                    },
                    {
                        "Update": {
                            "TableName": orders_table,
                            "Key": {"order_id": serialize_value(order_id)},
                            "UpdateExpression": "SET " + ", ".join(ord_clauses),
                            "ConditionExpression": "attribute_exists(order_id)",
                            "ExpressionAttributeNames": ord_names,
                            "ExpressionAttributeValues": ord_values,
                        }
                    },
                ]
            )
            return DeliveryRepository.get_by_id(delivery_id)
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(
                exc,
                operation="DeliveryRepository.update_delivery_and_order_status",
                conflict_message="Delivery status transition conflicted with current state.",
            )
