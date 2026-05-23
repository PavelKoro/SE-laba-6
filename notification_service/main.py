"""RabbitMQ consumer for warehouse notification events.

The service subscribes to all events from the `warehouse.events` topic exchange
and imitates notification handling by writing processed events to stdout.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

import pika

EXCHANGE_NAME = os.getenv("RABBITMQ_EXCHANGE", "warehouse.events")
EXCHANGE_TYPE = "topic"
QUEUE_NAME = os.getenv("RABBITMQ_NOTIFICATION_QUEUE", "notification.events")
BINDING_KEY = os.getenv("RABBITMQ_BINDING_KEY", "#")
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")
RECONNECT_DELAY_SECONDS = int(os.getenv("RABBITMQ_RECONNECT_DELAY_SECONDS", "5"))


def build_connection_parameters() -> pika.URLParameters:
    """Create RabbitMQ connection parameters with defensive timeouts."""
    parameters = pika.URLParameters(RABBITMQ_URL)
    parameters.heartbeat = 30
    parameters.blocked_connection_timeout = 10
    parameters.socket_timeout = 10
    return parameters


def process_event(event: dict[str, Any]) -> None:
    """Imitate successful notification processing for a domain event."""
    event_type = event.get("event_type")
    event_id = event.get("event_id")
    payload = event.get("payload", {})
    print(
        "notification_service: обработано событие "
        f"event_type={event_type}, event_id={event_id}, "
        f"payload={json.dumps(payload, ensure_ascii=False)}",
        flush=True,
    )


def on_message(channel, method, properties, body: bytes) -> None:  # noqa: ANN001
    """Handle one RabbitMQ message with manual ack after processing."""
    try:
        event = json.loads(body.decode("utf-8"))
        if not isinstance(event, dict):
            raise ValueError("Ожидался JSON-объект события")
        process_event(event)
        channel.basic_ack(delivery_tag=method.delivery_tag)
    except Exception as error:  # pylint: disable=broad-except
        print(f"notification_service: ошибка обработки сообщения: {error}", flush=True)
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def consume_forever() -> None:
    """Reconnect to RabbitMQ forever and consume events when broker is available."""
    while True:
        connection = None
        try:
            print("notification_service: подключение к RabbitMQ...", flush=True)
            connection = pika.BlockingConnection(build_connection_parameters())
            channel = connection.channel()
            channel.exchange_declare(exchange=EXCHANGE_NAME, exchange_type=EXCHANGE_TYPE, durable=True)
            channel.queue_declare(queue=QUEUE_NAME, durable=True)
            channel.queue_bind(queue=QUEUE_NAME, exchange=EXCHANGE_NAME, routing_key=BINDING_KEY)
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue=QUEUE_NAME, on_message_callback=on_message, auto_ack=False)
            print(
                "notification_service: слушаю очередь "
                f"{QUEUE_NAME}, exchange={EXCHANGE_NAME}, binding_key={BINDING_KEY}",
                flush=True,
            )
            channel.start_consuming()
        except KeyboardInterrupt:
            print("notification_service: остановка по KeyboardInterrupt", flush=True)
            break
        except Exception as error:  # pylint: disable=broad-except
            print(
                "notification_service: RabbitMQ временно недоступен или соединение потеряно: "
                f"{error}. Повтор подключения через {RECONNECT_DELAY_SECONDS} сек.",
                flush=True,
            )
            time.sleep(RECONNECT_DELAY_SECONDS)
        finally:
            if connection is not None and not connection.is_closed:
                try:
                    connection.close()
                except Exception as error:  # pylint: disable=broad-except
                    print(f"notification_service: ошибка закрытия соединения: {error}", flush=True)


if __name__ == "__main__":
    consume_forever()
