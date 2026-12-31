from botocore.exceptions import BotoCoreError, ClientError
from app.aws.dynamodb import (
    from_dynamodb,
    get_table,
    to_dynamodb,
    translate_dynamodb_error,
)


class CartRepository:
    """DynamoDB repository for FoodDelivery_Carts (PK=customer_id)."""

    @staticmethod
    def _table():
        return get_table("CARTS_TABLE")

    @staticmethod
    def get_by_customer_id(customer_id):
        try:
            resp = CartRepository._table().get_item(Key={"customer_id": customer_id})
            item = resp.get("Item")
            return from_dynamodb(item) if item else None
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="CartRepository.get_by_customer_id")

    @staticmethod
    def save_cart(cart_data):
        try:
            CartRepository._table().put_item(Item=to_dynamodb(cart_data))
            return cart_data
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="CartRepository.save_cart")

    @staticmethod
    def clear_cart(customer_id):
        try:
            CartRepository._table().delete_item(Key={"customer_id": customer_id})
            return True
        except (ClientError, BotoCoreError) as exc:
            translate_dynamodb_error(exc, operation="CartRepository.clear_cart")
