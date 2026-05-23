"""Best-effort RabbitMQ publisher for warehouse_api_service.

The service publishes domain events after successful write operations, but
HTTP requests are not failed only because RabbitMQ is unavailable.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any

import pika

EXCHANGE_NAME = os.getenv("RABBITMQ_EXCHANGE", "warehouse.events")
EXCHANGE_TYPE = "topic"
NOTIFICATION_QUEUE_NAME = os.getenv("RABBITMQ_NOTIFICATION_QUEUE", "notification.events")
NOTIFICATION_BINDING_KEY = os.getenv("RABBITMQ_BINDING_KEY", "#")
DEFAULT_RABBITMQ_URL = "amqp://guest:guest@rabbitmq:5672/"

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def build_event(event_type: str, actor: dict[str, Any] | None, payload: dict[str, Any]) -> dict[str, Any]:
    """Build a common JSON event envelope for RabbitMQ messages."""
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "occurred_at": _utc_now_iso(),
        "producer": "warehouse_api_service",
        "actor": actor,
        "payload": payload,
    }


def publish_event(event: dict[str, Any]) -> None:
    """Publish event to RabbitMQ in best-effort mode.

    This function never raises to API handlers, so existing endpoint responses
    and status codes remain stable if the broker is temporarily down.
    """
    try:
        rabbitmq_url = os.getenv("RABBITMQ_URL", DEFAULT_RABBITMQ_URL)
        parameters = pika.URLParameters(rabbitmq_url)
        parameters.heartbeat = 30
        parameters.blocked_connection_timeout = 5
        parameters.socket_timeout = 5

        connection = pika.BlockingConnection(parameters)
        try:
            channel = connection.channel()
            channel.exchange_declare(exchange=EXCHANGE_NAME, exchange_type=EXCHANGE_TYPE, durable=True)
            channel.queue_declare(queue=NOTIFICATION_QUEUE_NAME, durable=True)
            channel.queue_bind(
                queue=NOTIFICATION_QUEUE_NAME,
                exchange=EXCHANGE_NAME,
                routing_key=NOTIFICATION_BINDING_KEY,
            )

            body = json.dumps(event, ensure_ascii=False, default=str).encode("utf-8")
            channel.basic_publish(
                exchange=EXCHANGE_NAME,
                routing_key=event["event_type"],
                body=body,
                properties=pika.BasicProperties(
                    content_type="application/json",
                    delivery_mode=pika.DeliveryMode.Persistent,
                    message_id=event["event_id"],
                    type=event["event_type"],
                    timestamp=int(datetime.now(timezone.utc).timestamp()),
                ),
            )
        finally:
            try:
                connection.close()
            except Exception:  # pragma: no cover - defensive cleanup
                logger.exception("Не удалось закрыть соединение RabbitMQ")
    except Exception as error:  # pylint: disable=broad-except
        logger.warning("RabbitMQ недоступен, событие не опубликовано: %s", error)
