# ЛР-6: Event-Driven архитектура для системы управления складом

Проект реализует вариант №18 **«Система управления складом»** на FastAPI и MongoDB. Для лабораторной работы №6 добавлена событийная архитектура на **RabbitMQ**: API-сервисы публикуют события после успешных write-операций, а `notification_service` получает события из очереди и логирует их обработку.

## Сервисы

| Сервис | Порт | Назначение |
|---|---:|---|
| `user_api_service` | `8001` | Регистрация пользователей/администраторов, логин, поиск пользователей. |
| `warehouse_api_service` | `8002` | Добавление товаров, остатки, поступления, списания. |
| `mongo` | `27017` | База данных MongoDB. |
| `rabbitmq` | `5672`, `15672` | Брокер сообщений и Management UI. |
| `notification_service` | без HTTP-порта | RabbitMQ consumer для обработки событий. |

## Реализованные REST API

### `user_api_service`

- `POST /api/v1/user/create`
- `POST /api/v1/admin/create`
- `POST /api/v1/login`
- `GET /api/v1/user/search/login`
- `GET /api/v1/user/search/name`

### `warehouse_api_service`

- `GET /api/v1/user/hello`
- `GET /api/v1/admin/hello`
- `POST /api/v1/product/add`
- `GET /api/v1/product/search`
- `GET /api/v1/product/balances`
- `POST /api/v1/receipt/create`
- `GET /api/v1/receipt/history`
- `POST /api/v1/product/write_off`

Публичные URL и HTTP-методы исходных эндпоинтов сохранены.

## Event-Driven часть

RabbitMQ-настройки:

- Exchange: `warehouse.events`
- Exchange type: `topic`
- Queue: `notification.events`
- Binding key: `#`
- Routing key: совпадает с `event_type`
- Delivery guarantee: `at-least-once`
- Формат: JSON envelope

Реализованные события:

- `user.created`
- `admin.created`
- `user.logged_in`
- `product.added`
- `product.receipt_created`
- `product.written_off`

## Запуск проекта

Запуск с пересборкой образов:

```bash
docker compose up --build
```

Запуск в фоновом режиме:

```bash
docker compose up --build -d
```

Проверка состояния контейнеров:

```bash
docker compose ps
```

RabbitMQ Management UI:

```text
http://localhost:15672
```

Логин и пароль RabbitMQ по умолчанию:

```text
guest / guest
```

## Проверка API и событий

Ниже приведён полный сценарий проверки. Все команды можно выполнить последовательно из терминала.

### 1. Создать обычного пользователя

```bash
curl -i -s -X POST http://localhost:8001/api/v1/user/create \
  -H "Content-Type: application/json" \
  -d '{"login":"ivan.ivanov","first_name":"Иван","last_name":"Иванов","email":"ivan@gmail.com","password":"secret"}'
```

Ожидаемый результат: HTTP `200 OK` и ответ:

```json
{"message":"Вы зарегистрированы"}
```

В RabbitMQ публикуется событие `user.created`.

### 2. Создать администратора

```bash
curl -i -s -X POST http://localhost:8001/api/v1/admin/create \
  -H "Content-Type: application/json" \
  -d '{"login":"admin.user","first_name":"Иван","last_name":"Админов","email":"admin@admin.ru","password":"secret"}'
```

Ожидаемый результат: HTTP `200 OK` и ответ:

```json
{"message":"Вы зарегистрированы"}
```

В RabbitMQ публикуется событие `admin.created`.

### 3. Выполнить логин и сохранить JWT

```bash
TOKEN=$(curl -s -X POST http://localhost:8001/api/v1/login \
  -H "Content-Type: application/json" \
  -d '{"login":"ivan.ivanov","password":"secret"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

echo "$TOKEN"
```

В RabbitMQ публикуется событие `user.logged_in`.

### 4. Проверить пользовательский endpoint warehouse-сервиса

```bash
curl -i -s -X GET http://localhost:8002/api/v1/user/hello \
  -H "Authorization: Bearer $TOKEN"
```

### 5. Добавить товар на склад

```bash
curl -i -s -X POST http://localhost:8002/api/v1/product/add \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"id":1,"name":"Ноутбук Lenovo ThinkPad"}'
```

В RabbitMQ публикуется событие `product.added`.

### 6. Создать поступление товара

```bash
curl -i -s -X POST http://localhost:8002/api/v1/receipt/create \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"name":"Ноутбук Lenovo ThinkPad","quantity":10}'
```

В RabbitMQ публикуется событие `product.receipt_created`.

### 7. Получить остатки товаров

```bash
curl -i -s -X GET http://localhost:8002/api/v1/product/balances \
  -H "Authorization: Bearer $TOKEN"
```

### 8. Найти товар по названию

```bash
curl -i -s -X GET 'http://localhost:8002/api/v1/product/search?name=Ноутбук%20Lenovo%20ThinkPad' \
  -H "Authorization: Bearer $TOKEN"
```

### 9. Получить историю поступлений

```bash
curl -i -s -X GET http://localhost:8002/api/v1/receipt/history \
  -H "Authorization: Bearer $TOKEN"
```

### 10. Списать товар со склада

```bash
curl -i -s -X POST http://localhost:8002/api/v1/product/write_off \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"name":"Ноутбук Lenovo ThinkPad","quantity":2}'
```

В RabbitMQ публикуется событие `product.written_off`.

## Проверка consumer

Посмотреть логи `notification_service`:

```bash
docker compose logs -f notification_service
```

Пример ожидаемой строки:

```text
notification_service: обработано событие event_type=product.receipt_created, event_id=2c9d5c65-9c70-4a4a-a4b4-42a3a6f0ce42, payload={"product_name":"Ноутбук Lenovo ThinkPad","quantity":10,"current_quantity":10,"owner_id":"64f000000000000000000011","receipt":{"name":"Ноутбук Lenovo ThinkPad","quantity":10,"time":"23.05.2026 12:04:00"}}
```

Проверить очередь в RabbitMQ Management UI:

1. Открыть `http://localhost:15672`.
2. Войти с логином `guest` и паролем `guest`.
3. Перейти во вкладку `Queues and Streams`.
4. Открыть очередь `notification.events`.
5. Проверить входящие/обработанные сообщения.

## CQRS

В проекте применено концептуальное разделение CQRS.

Write side, то есть команды:

- `POST /api/v1/user/create`
- `POST /api/v1/admin/create`
- `POST /api/v1/login`
- `POST /api/v1/product/add`
- `POST /api/v1/receipt/create`
- `POST /api/v1/product/write_off`

Read side, то есть запросы:

- `GET /api/v1/user/search/login`
- `GET /api/v1/user/search/name`
- `GET /api/v1/product/search`
- `GET /api/v1/product/balances`
- `GET /api/v1/receipt/history`

Отдельная read-модель в рамках лабораторной не создавалась, чтобы не менять существующие публичные API. События уже позволяют добавить такую модель позднее через отдельный consumer.

## Документация

- `event_driven_design.md` — описание архитектуры, RabbitMQ-схемы, producer/consumer, гарантий доставки и CQRS.
- `event_catalog.md` — каталог событий с payload и примерами JSON.

## Остановка проекта

Остановить контейнеры без удаления данных MongoDB:

```bash
docker compose down
```

Остановить контейнеры и удалить volume MongoDB, чтобы начать проверку с чистой базы:

```bash
docker compose down -v
```

## Что важно по надёжности

Producer работает в режиме best-effort: если RabbitMQ временно недоступен, HTTP-ответ существующего API не ломается. Для production-уровня лучше добавить outbox-паттерн, чтобы событие сохранялось вместе с доменным изменением и гарантированно публиковалось отдельным воркером.
