"""
DynamoDB table definitions, GSIs, and idempotent provisioning helpers.
"""

import logging
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


def build_table_definitions(config):
    """Return CreateTable parameter dicts for all 8 platform tables."""
    users_table = config.get("USERS_TABLE", "FoodDelivery_Users")
    restaurants_table = config.get("RESTAURANTS_TABLE", "FoodDelivery_Restaurants")
    menus_table = config.get("MENUS_TABLE", "FoodDelivery_Menus")
    orders_table = config.get("ORDERS_TABLE", "FoodDelivery_Orders")
    deliveries_table = config.get("DELIVERIES_TABLE", "FoodDelivery_Deliveries")
    carts_table = config.get("CARTS_TABLE", "FoodDelivery_Carts")
    notifications_table = config.get(
        "NOTIFICATIONS_TABLE", "FoodDelivery_Notifications"
    )
    audit_logs_table = config.get("AUDIT_LOGS_TABLE", "FoodDelivery_AuditLogs")

    return [
        {
            "TableName": users_table,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "email", "AttributeType": "S"},
                {"AttributeName": "role", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "user_id", "KeyType": "HASH"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "email-index",
                    "KeySchema": [{"AttributeName": "email", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "role-index",
                    "KeySchema": [
                        {"AttributeName": "role", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
        },
        {
            "TableName": restaurants_table,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "restaurant_id", "AttributeType": "S"},
                {"AttributeName": "owner_id", "AttributeType": "S"},
                {"AttributeName": "entity_type", "AttributeType": "S"},
                {"AttributeName": "cuisine_lower", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "restaurant_id", "KeyType": "HASH"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "owner-index",
                    "KeySchema": [
                        {"AttributeName": "owner_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "entity-created-index",
                    "KeySchema": [
                        {"AttributeName": "entity_type", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "cuisine-index",
                    "KeySchema": [
                        {"AttributeName": "cuisine_lower", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
        },
        {
            "TableName": menus_table,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "restaurant_id", "AttributeType": "S"},
                {"AttributeName": "menu_id", "AttributeType": "S"},
                {"AttributeName": "category_lower", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "restaurant_id", "KeyType": "HASH"},
                {"AttributeName": "menu_id", "KeyType": "RANGE"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "menu-id-index",
                    "KeySchema": [{"AttributeName": "menu_id", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "category-index",
                    "KeySchema": [
                        {"AttributeName": "category_lower", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
        },
        {
            "TableName": orders_table,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "order_id", "AttributeType": "S"},
                {"AttributeName": "customer_id", "AttributeType": "S"},
                {"AttributeName": "restaurant_id", "AttributeType": "S"},
                {"AttributeName": "delivery_partner_id", "AttributeType": "S"},
                {"AttributeName": "order_status", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "order_id", "KeyType": "HASH"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "customer-orders-index",
                    "KeySchema": [
                        {"AttributeName": "customer_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "restaurant-orders-index",
                    "KeySchema": [
                        {"AttributeName": "restaurant_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "delivery-partner-orders-index",
                    "KeySchema": [
                        {"AttributeName": "delivery_partner_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "status-orders-index",
                    "KeySchema": [
                        {"AttributeName": "order_status", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
        },
        {
            "TableName": deliveries_table,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "delivery_id", "AttributeType": "S"},
                {"AttributeName": "order_id", "AttributeType": "S"},
                {"AttributeName": "delivery_partner_id", "AttributeType": "S"},
                {"AttributeName": "assigned_at", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "delivery_id", "KeyType": "HASH"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "order-delivery-index",
                    "KeySchema": [{"AttributeName": "order_id", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "partner-deliveries-index",
                    "KeySchema": [
                        {"AttributeName": "delivery_partner_id", "KeyType": "HASH"},
                        {"AttributeName": "assigned_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
        },
        {
            "TableName": carts_table,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "customer_id", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "customer_id", "KeyType": "HASH"},
            ],
        },
        {
            "TableName": notifications_table,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "notification_id", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "outbox_status", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "notification_id", "KeyType": "HASH"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "user-notifications-index",
                    "KeySchema": [
                        {"AttributeName": "user_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "outbox-status-index",
                    "KeySchema": [
                        {"AttributeName": "outbox_status", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
        },
        {
            "TableName": audit_logs_table,
            "BillingMode": "PAY_PER_REQUEST",
            "AttributeDefinitions": [
                {"AttributeName": "audit_id", "AttributeType": "S"},
                {"AttributeName": "entity_type", "AttributeType": "S"},
                {"AttributeName": "admin_id", "AttributeType": "S"},
                {"AttributeName": "created_at", "AttributeType": "S"},
            ],
            "KeySchema": [
                {"AttributeName": "audit_id", "KeyType": "HASH"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "entity-created-index",
                    "KeySchema": [
                        {"AttributeName": "entity_type", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
                {
                    "IndexName": "admin-created-index",
                    "KeySchema": [
                        {"AttributeName": "admin_id", "KeyType": "HASH"},
                        {"AttributeName": "created_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                },
            ],
        },
    ]


def ensure_tables_exist(client, config):
    """Idempotently create missing DynamoDB tables and wait until ACTIVE."""
    existing = set(client.list_tables().get("TableNames", []))
    created = []
    skipped = []

    for table_def in build_table_definitions(config):
        name = table_def["TableName"]
        if name in existing:
            skipped.append(name)
            continue
        try:
            client.create_table(**table_def)
            waiter = client.get_waiter("table_exists")
            waiter.wait(TableName=name, WaiterConfig={"Delay": 1, "MaxAttempts": 30})
            created.append(name)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ResourceInUseException":
                skipped.append(name)
            else:
                raise
    return {"created": created, "skipped": skipped}
