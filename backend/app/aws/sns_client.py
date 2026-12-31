"""
AWS SNS client integration module.

Uses IAM instance profiles / standard Boto3 credential chain in production and
configurable topic ARNs with bounded retries and structured logging.
"""

import json
import logging
import time
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from flask import current_app

logger = logging.getLogger(__name__)

_RETRYABLE_SNS_CODES = {
    "ThrottledException",
    "Throttling",
    "ThrottlingException",
    "InternalError",
    "InternalFailure",
    "ServiceUnavailable",
    "RequestTimeout",
}


def get_sns_client():
    """Initialize a Boto3 SNS client using environment region and safe timeouts."""
    region = current_app.config.get("AWS_REGION", "ap-south-1")
    connect_timeout = int(current_app.config.get("DYNAMODB_CONNECT_TIMEOUT", 5))
    read_timeout = int(current_app.config.get("DYNAMODB_READ_TIMEOUT", 10))
    cfg = Config(
        region_name=region,
        connect_timeout=connect_timeout,
        read_timeout=read_timeout,
        retries={"max_attempts": 1, "mode": "standard"},
    )
    return boto3.client("sns", region_name=region, config=cfg)


def resolve_topic_arn(event_type: str) -> str | None:
    """Resolve configurable SNS topic ARN for the event category."""
    upper = str(event_type or "").upper()
    if "DELIVERY" in upper or upper in {"ORDER_PICKED_UP", "ORDER_IN_TRANSIT", "ORDER_OUT_FOR_DELIVERY", "ORDER_DELIVERED"}:
        domain_arn = current_app.config.get("SNS_DELIVERY_TOPIC_ARN")
        if domain_arn:
            return domain_arn
    order_arn = current_app.config.get("SNS_ORDER_TOPIC_ARN")
    if order_arn:
        return order_arn
    return current_app.config.get("SNS_TOPIC_ARN") or None


def _is_retryable_error(exc: Exception) -> bool:
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "")
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0)
        return code in _RETRYABLE_SNS_CODES or int(status or 0) >= 500
    return isinstance(exc, BotoCoreError)


class SnsClient:
    """Reusable AWS SNS publisher with bounded retries and non-fatal failure handling."""

    @staticmethod
    def publish_event(event_payload: dict, subject: str | None = None, topic_arn: str | None = None) -> dict:
        enabled = bool(current_app.config.get("SNS_ENABLED", False))
        event_type = str(event_payload.get("event_type", "PLATFORM_EVENT"))
        order_id = str(event_payload.get("order_id", ""))
        event_id = str(event_payload.get("event_id", ""))

        if not enabled:
            logger.info(
                "SNS disabled; skipping publish event_type=%s event_id=%s order_id=%s",
                event_type,
                event_id,
                order_id,
            )
            return {
                "status": "DISABLED",
                "message_id": None,
                "attempts": 0,
                "error": None,
            }

        target_arn = topic_arn or resolve_topic_arn(event_type)
        if not target_arn:
            msg = "SNS is enabled but no SNS topic ARN is configured."
            logger.warning(
                "SNS topic missing event_type=%s event_id=%s order_id=%s",
                event_type,
                event_id,
                order_id,
            )
            return {
                "status": "FAILED",
                "message_id": None,
                "attempts": 0,
                "error": msg,
            }

        max_retries = max(1, int(current_app.config.get("SNS_MAX_RETRIES", 3)))
        base_delay = float(current_app.config.get("SNS_RETRY_BASE_DELAY", 0.2))

        attrs = {
            "event_type": {"DataType": "String", "StringValue": event_type},
        }
        if order_id:
            attrs["order_id"] = {"DataType": "String", "StringValue": order_id}
        if event_id:
            attrs["event_id"] = {"DataType": "String", "StringValue": event_id}

        publish_kwargs = {
            "TopicArn": target_arn,
            "Message": json.dumps(event_payload, sort_keys=True),
            "MessageAttributes": attrs,
        }
        if subject:
            publish_kwargs["Subject"] = str(subject)[:100]

        client = get_sns_client()
        last_error = None

        for attempt in range(1, max_retries + 1):
            try:
                response = client.publish(**publish_kwargs)
                message_id = response.get("MessageId")
                logger.info(
                    "SNS publish succeeded event_type=%s event_id=%s order_id=%s message_id=%s attempt=%s",
                    event_type,
                    event_id,
                    order_id,
                    message_id,
                    attempt,
                )
                return {
                    "status": "PUBLISHED",
                    "message_id": message_id,
                    "attempts": attempt,
                    "error": None,
                }
            except (ClientError, BotoCoreError) as exc:
                last_error = str(exc)
                retryable = _is_retryable_error(exc)
                logger.error(
                    "SNS publish attempt=%s failed event_type=%s event_id=%s retryable=%s err=%s",
                    attempt,
                    event_type,
                    event_id,
                    retryable,
                    last_error,
                )
                if not retryable or attempt >= max_retries:
                    return {
                        "status": "FAILED",
                        "message_id": None,
                        "attempts": attempt,
                        "error": last_error,
                    }
                time.sleep(base_delay * (2 ** (attempt - 1)))

        return {
            "status": "FAILED",
            "message_id": None,
            "attempts": max_retries,
            "error": last_error or "Unknown SNS publish failure",
        }
