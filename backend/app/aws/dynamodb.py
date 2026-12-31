"""
Reusable Amazon DynamoDB connection manager, serialization, pagination,
and AWS error translation layer.

Supports:
- Local development via DYNAMODB_ENDPOINT_URL (e.g., http://localhost:8000)
- Production AWS DynamoDB via EC2 IAM Instance Profile (no hardcoded keys)
"""

import base64
import json
import logging
from decimal import Decimal
import boto3
from boto3.dynamodb.types import TypeSerializer
from botocore.config import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError, EndpointConnectionError
from flask import current_app
from app.utils.exceptions import (
    BadRequestError,
    ConflictError,
    InternalServerError,
    ServiceUnavailableError,
)

logger = logging.getLogger(__name__)


def _build_boto_config():
    return BotoConfig(
        connect_timeout=current_app.config.get("DYNAMODB_CONNECT_TIMEOUT", 5),
        read_timeout=current_app.config.get("DYNAMODB_READ_TIMEOUT", 10),
        retries={
            "max_attempts": current_app.config.get("DYNAMODB_MAX_ATTEMPTS", 3),
            "mode": "standard",
        },
    )


def _client_kwargs():
    region = current_app.config.get("AWS_REGION", "ap-south-1")
    kwargs = {
        "region_name": region,
        "config": _build_boto_config(),
    }
    endpoint_url = current_app.config.get("DYNAMODB_ENDPOINT_URL")
    if endpoint_url:
        kwargs["endpoint_url"] = endpoint_url
    return kwargs


def get_dynamodb_resource():
    """Return a Boto3 DynamoDB resource configured for local or AWS production."""
    return boto3.resource("dynamodb", **_client_kwargs())


def get_dynamodb_client():
    """Return a low-level Boto3 DynamoDB client (used for transactions and DDL)."""
    return boto3.client("dynamodb", **_client_kwargs())


def get_table(table_config_key: str):
    """Return a Boto3 DynamoDB Table handle using config key (e.g. 'USERS_TABLE')."""
    table_name = current_app.config[table_config_key]
    return get_dynamodb_resource().Table(table_name)


def check_dynamodb_connection() -> bool:
    """Verify DynamoDB connectivity via DescribeTable (matches least-privilege IAM policy)."""
    try:
        users_table = current_app.config.get("USERS_TABLE", "FoodDelivery_Users")
        get_dynamodb_client().describe_table(TableName=users_table)
        return True
    except (ClientError, BotoCoreError) as exc:
        translate_dynamodb_error(exc, operation="check_connection")


def to_dynamodb(value):
    """Recursively convert Python floats into DynamoDB-safe Decimals."""
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: to_dynamodb(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [to_dynamodb(v) for v in value]
    return value


def from_dynamodb(value):
    """Recursively convert DynamoDB Decimals back to native Python ints/floats."""
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    if isinstance(value, dict):
        return {k: from_dynamodb(v) for k, v in value.items()}
    if isinstance(value, list):
        return [from_dynamodb(v) for v in value]
    return value


_TYPE_SERIALIZER = TypeSerializer()


def serialize_item(item: dict) -> dict:
    """Serialize a Python/Decimal dict into low-level DynamoDB AttributeValue map."""
    cleaned = to_dynamodb(item)
    return {k: _TYPE_SERIALIZER.serialize(v) for k, v in cleaned.items()}


def serialize_value(value):
    """Serialize a single Python/Decimal value into low-level DynamoDB AttributeValue."""
    return _TYPE_SERIALIZER.serialize(to_dynamodb(value))


def encode_cursor(last_evaluated_key):
    """Encode DynamoDB LastEvaluatedKey into an opaque base64 pagination cursor."""
    if not last_evaluated_key:
        return None
    raw = json.dumps(from_dynamodb(last_evaluated_key)).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor):
    """Decode an opaque base64 pagination cursor into ExclusiveStartKey."""
    if not cursor:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        decoded = json.loads(raw)
        if not isinstance(decoded, dict):
            raise ValueError("Cursor payload must be an object")
        return decoded
    except Exception as exc:
        raise BadRequestError("Invalid pagination cursor.") from exc


def translate_dynamodb_error(exc, operation="database operation", conflict_message=None):
    """Translate Boto3/Botocore exceptions into safe, consistent AppError responses."""
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "")
        logger.warning("DynamoDB ClientError during %s: %s", operation, code)

        if code == "ConditionalCheckFailedException":
            raise ConflictError(
                conflict_message or "Operation conflicted with current resource state."
            ) from exc

        if code == "TransactionCanceledException":
            reasons = exc.response.get("CancellationReasons", [])
            if any(r.get("Code") == "ConditionalCheckFailed" for r in reasons):
                raise ConflictError(
                    conflict_message or "Transaction condition failed due to a resource conflict."
                ) from exc
            raise ConflictError("Database transaction was cancelled.") from exc

        if code == "ResourceNotFoundException":
            raise ServiceUnavailableError(
                "Required database table is missing or not initialized."
            ) from exc

        if code in {"ProvisionedThroughputExceededException", "ThrottlingException", "RequestLimitExceeded"}:
            raise ServiceUnavailableError(
                "Database is experiencing high traffic. Please retry shortly."
            ) from exc

        if code == "ValidationException":
            raise BadRequestError("Invalid database query or attribute parameters.") from exc

        if code in {"AccessDeniedException", "UnrecognizedClientException"}:
            logger.error("AWS authorization error during %s: %s", operation, code)
            raise InternalServerError("Database service authorization error.") from exc

        raise InternalServerError("Database operation failed.") from exc

    if isinstance(exc, EndpointConnectionError):
        logger.error("DynamoDB endpoint unreachable during %s: %s", operation, exc)
        raise ServiceUnavailableError("Unable to reach DynamoDB service endpoint.") from exc

    if isinstance(exc, BotoCoreError):
        logger.error("Botocore error during %s: %s", operation, exc)
        raise ServiceUnavailableError("Database connection error occurred.") from exc

    raise exc
