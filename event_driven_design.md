# ЛР-6: Проектирование Event-Driven архитектуры

## 1. Контекст системы

Вариант №18 — **«Система управления складом»**. В исходном проекте сохранены два FastAPI-сервиса:

- `user_api_service` — регистрация обычных пользователей, регистрация администраторов, логин, поиск пользователей по логину и по маске имени/фамилии.
- `warehouse_api_service` — операции со складом: добавление товаров, поиск товаров, просмотр остатков, создание поступлений, просмотр истории поступлений, списание товаров.

Для ЛР-6 в проект добавлена событийная часть на RabbitMQ. Существующие публичные REST-эндпоинты, HTTP-методы и URL не менялись.

## 2. Цель Event-Driven части

Складская система содержит write-операции, после которых другим сервисам полезно получить уведомление о произошедшем факте. Например, после создания поступления товара можно отправить уведомление, обновить внешнюю read-модель, пересчитать аналитику или запустить проверку низкого остатка.

В этой лабораторной работе реализован простой событийный поток:

1. REST-клиент вызывает командный эндпоинт.
2. Сервис выполняет бизнес-операцию в MongoDB.
3. Только после успешного завершения операции сервис публикует доменное событие в RabbitMQ.
4. `notification_service` получает событие из очереди и имитирует обработку через запись в лог.

## 3. Сервисы

| Сервис | Роль | Описание |
|---|---|---|
| `mongo` | Хранилище | MongoDB для пользователей, товаров и поступлений. |
| `rabbitmq` | Брокер сообщений | Принимает события от producer-сервисов и маршрутизирует их consumer-сервисам. |
| `user_api_service` | Producer | Публикует события `user.created`, `admin.created`, `user.logged_in`. |
| `warehouse_api_service` | Producer | Публикует события `product.added`, `product.receipt_created`, `product.written_off`. |
| `notification_service` | Consumer | Подписывается на очередь `notification.events`, читает события и пишет понятный лог обработки. |

## 4. Выбор брокера сообщений

Выбран **RabbitMQ**, потому что для учебной микросервисной системы он хорошо подходит под publish/subscribe-сценарий, поддерживает exchange/queue/routing-key модель и проще разворачивается через Docker Compose, чем Kafka. Для текущего варианта важны не потоковая аналитика и хранение больших логов событий, а надёжная доставка доменных уведомлений подписчикам.

## 5. RabbitMQ-схема

Используется topic routing:

- Exchange: `warehouse.events`
- Exchange type: `topic`
- Queue: `notification.events`
- Binding key: `#`
- Routing key: совпадает с `event_type`

Так как очередь подписана через `#`, `notification_service` получает все события из exchange. Для устойчивости при порядке запуска сервисов durable queue `notification.events` объявляется и в consumer, и в producer-модулях перед публикацией: если consumer временно не запущен, очередь всё равно уже может принять persistent-сообщение. Позднее можно добавить отдельные очереди и подписки, например:

- `analytics.events` с binding key `product.*`
- `security.events` с binding key `user.logged_in`
- `stock-monitor.events` с binding key `product.receipt_created` и `product.written_off`

## 6. Producer-сервисы

### `user_api_service`

Публикует события после успешных операций:

| Команда | Событие |
|---|---|
| `POST /api/v1/user/create` | `user.created` |
| `POST /api/v1/admin/create` | `admin.created` |
| `POST /api/v1/login` | `user.logged_in` |

Если регистрация или логин завершились ошибкой, событие не публикуется.

### `warehouse_api_service`

Публикует события после успешных операций:

| Команда | Событие |
|---|---|
| `POST /api/v1/product/add` | `product.added` |
| `POST /api/v1/receipt/create` | `product.receipt_created` |
| `POST /api/v1/product/write_off` | `product.written_off` |

Если товар не найден, недостаточно остатка, пользователь из токена отсутствует в базе или операция завершилась исключением, событие не публикуется.

## 7. Consumer-сервис

Добавлен сервис `notification_service`:

- подключается к RabbitMQ по `RABBITMQ_URL`;
- объявляет durable exchange `warehouse.events` типа `topic`;
- объявляет durable queue `notification.events`;
- привязывает очередь к exchange с routing key `#`;
- использует `basic_qos(prefetch_count=1)`;
- использует `auto_ack=False`;
- вызывает `basic_ack` только после успешной обработки;
- при ошибке обработки вызывает `basic_nack(..., requeue=False)`;
- при недоступности RabbitMQ не завершает работу окончательно, а переподключается в цикле;
- пишет логи на русском языке.

Пример лога:

```text
notification_service: обработано событие event_type=product.receipt_created, event_id=2c9d5c65-9c70-4a4a-a4b4-42a3a6f0ce42, payload={"product_name":"Ноутбук Lenovo ThinkPad","quantity":10,"current_quantity":10}
```

## 8. Формат JSON envelope

Все события публикуются в едином формате:

```json
{
  "event_id": "2c9d5c65-9c70-4a4a-a4b4-42a3a6f0ce42",
  "event_type": "product.added",
  "occurred_at": "2026-05-23T12:00:00Z",
  "producer": "warehouse_api_service",
  "actor": {
    "user_id": "64f000000000000000000010",
    "email": "admin@example.com",
    "role": "admin"
  },
  "payload": {
    "product_id": 1,
    "name": "Ноутбук Lenovo ThinkPad",
    "quantity": 0,
    "owner_id": "64f000000000000000000010"
  }
}
```

Поля envelope:

| Поле | Назначение |
|---|---|
| `event_id` | Уникальный UUID события. Нужен для трассировки и идемпотентности consumer. |
| `event_type` | Тип события. Он же используется как routing key. |
| `occurred_at` | UTC-время создания события в ISO-формате. |
| `producer` | Имя сервиса-источника события. |
| `actor` | Пользователь, инициировавший действие. |
| `payload` | Доменные данные события. |

## 9. Гарантии доставки

Для лабораторной работы используется семантика **at-least-once**.

Реализованные меры надёжности:

1. Exchange `warehouse.events` объявлен как durable.
2. Queue `notification.events` объявлена как durable.
3. Сообщения публикуются как persistent: `delivery_mode=pika.DeliveryMode.Persistent`.
4. Consumer использует manual acknowledgements.
5. `basic_ack` вызывается только после успешной обработки события.
6. `basic_qos(prefetch_count=1)` ограничивает выдачу сообщений одному consumer до подтверждения предыдущего.

Важно: `at-least-once` означает, что сообщение не должно потеряться при типовых сбоях, но может быть доставлено повторно. Поэтому реальный consumer должен быть идемпотентным. В текущей учебной реализации идемпотентность описана на уровне архитектуры: downstream-сервис должен хранить обработанные `event_id` и не применять один и тот же эффект повторно.

## 10. Best-effort публикация

В `user_api_service` и `warehouse_api_service` выбран best-effort-подход: если RabbitMQ временно недоступен, основной HTTP-запрос не падает только из-за ошибки публикации события. Причина — существующие REST-эндпоинты не должны менять поведение и формат ответов.

Ограничение такого подхода: если операция в MongoDB прошла успешно, но RabbitMQ недоступен, событие может не попасть в брокер. Для production-системы лучше добавить outbox-паттерн: сохранять событие в MongoDB в одной транзакционной границе с доменной операцией, а отдельный publisher-воркер будет надёжно доставлять outbox-события в RabbitMQ.

## 11. CQRS

CQRS применён концептуально: операции разделены на команды, изменяющие состояние, и запросы, читающие состояние.

### Commands, write side

| Команда | Назначение | Событие после успеха |
|---|---|---|
| `POST /api/v1/user/create` | Создать обычного пользователя | `user.created` |
| `POST /api/v1/admin/create` | Создать администратора | `admin.created` |
| `POST /api/v1/login` | Авторизовать пользователя | `user.logged_in` |
| `POST /api/v1/product/add` | Добавить товар на склад | `product.added` |
| `POST /api/v1/receipt/create` | Создать поступление товара | `product.receipt_created` |
| `POST /api/v1/product/write_off` | Списать товар со склада | `product.written_off` |

### Queries, read side

| Запрос | Назначение |
|---|---|
| `GET /api/v1/user/search/login` | Поиск пользователя по логину |
| `GET /api/v1/user/search/name` | Поиск пользователей по маске имени/фамилии |
| `GET /api/v1/product/search` | Поиск товара по названию |
| `GET /api/v1/product/balances` | Получение остатков товаров |
| `GET /api/v1/receipt/history` | Получение истории поступлений |

В текущей реализации отдельная read-модель не создавалась, чтобы не менять публичные API и не усложнять лабораторную сверх задания. При этом события уже позволяют добавить внешнюю read-модель позднее: отдельный consumer может подписаться на `warehouse.events`, читать события и обновлять собственную MongoDB/PostgreSQL/ElasticSearch/OpenSearch-проекцию.

## 12. Потоки событий

### Создание обычного пользователя

1. Клиент вызывает `POST /api/v1/user/create`.
2. `user_api_service` проверяет уникальность логина.
3. `user_api_service` сохраняет пользователя в MongoDB.
4. `user_api_service` публикует `user.created` в `warehouse.events`.
5. RabbitMQ маршрутизирует событие в `notification.events`.
6. `notification_service` читает событие, пишет лог и подтверждает обработку через `basic_ack`.

### Создание администратора

1. Клиент вызывает `POST /api/v1/admin/create`.
2. `user_api_service` сохраняет администратора с ролью `admin`.
3. Публикуется `admin.created`.
4. `notification_service` получает событие и подтверждает обработку.

### Успешный логин

1. Клиент вызывает `POST /api/v1/login`.
2. `user_api_service` проверяет пароль.
3. `user_api_service` создаёт JWT.
4. Публикуется `user.logged_in`.
5. `notification_service` получает событие.

### Добавление товара

1. Клиент вызывает `POST /api/v1/product/add` с JWT.
2. `warehouse_api_service` извлекает пользователя из токена.
3. Сервис создаёт товар в MongoDB с начальным количеством `0`.
4. Публикуется `product.added`.
5. `notification_service` получает событие.

### Создание поступления

1. Клиент вызывает `POST /api/v1/receipt/create` с JWT.
2. `warehouse_api_service` увеличивает остаток товара.
3. Сервис сохраняет запись поступления.
4. Публикуется `product.receipt_created`.
5. `notification_service` получает событие.

### Списание товара

1. Клиент вызывает `POST /api/v1/product/write_off` с JWT.
2. `warehouse_api_service` атомарно уменьшает остаток, если товара достаточно.
3. Публикуется `product.written_off`.
4. `notification_service` получает событие.

## 13. Что сделано в коде

Добавлены файлы:

- `user_api_service/rabbitmq.py` — publisher для пользовательских событий.
- `warehouse_api_service/rabbitmq.py` — publisher для складских событий.
- `notification_service/main.py` — RabbitMQ consumer.
- `notification_service/Dockerfile` — Docker-сборка consumer.
- `notification_service/requirements.txt` — зависимость `pika` для consumer.
- `docker-compose.yml` — запуск MongoDB, RabbitMQ, двух API-сервисов и consumer.
- `event_driven_design.md` — текущий документ.
- `event_catalog.md` — каталог событий.
- `README.md` — инструкция запуска и проверки.

Изменены файлы:

- `user_api_service/routes.py` — публикация `user.created`, `admin.created`, `user.logged_in` после успешных операций.
- `warehouse_api_service/routes.py` — публикация `product.added`, `product.receipt_created`, `product.written_off` после успешных операций.
- `user_api_service/requirements.txt` — добавлена зависимость `pika==1.3.2`.
- `warehouse_api_service/requirements.txt` — добавлена зависимость `pika==1.3.2`.

## 14. Как проверить работу

1. Запустить проект:

```bash
docker compose up --build
```

2. Выполнить write-команды через API: создать пользователя, выполнить логин, добавить товар, создать поступление, списать товар.
3. Посмотреть логи consumer:

```bash
docker compose logs -f notification_service
```

4. Открыть RabbitMQ Management UI:

```text
http://localhost:15672
```

Логин и пароль:

```text
guest / guest
```
