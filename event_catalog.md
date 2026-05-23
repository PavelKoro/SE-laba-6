# Каталог событий ЛР-6: вариант №18 «Система управления складом»

## Общая RabbitMQ-схема

- Exchange: `warehouse.events`
- Exchange type: `topic`
- Queue: `notification.events`
- Binding key: `#`
- Routing key: совпадает с названием события
- Delivery guarantee: `at-least-once`
- Consumer: `notification_service`
- Формат сообщения: JSON envelope

Общий envelope:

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
  "payload": {}
}
```

## `user.created`

**Когда возникает:** после успешного создания обычного пользователя через `POST /api/v1/user/create`.

**Producer:** `user_api_service`.

**Consumers:** `notification_service`.

**Routing key:** `user.created`.

**Delivery guarantee:** `at-least-once`.

**Payload:**

| Поле | Тип | Описание |
|---|---|---|
| `user_id` | string | MongoDB ObjectId созданного пользователя в строковом виде. |
| `login` | string | Логин пользователя. |
| `first_name` | string | Имя пользователя. |
| `last_name` | string | Фамилия пользователя. |
| `email` | string | Email пользователя. |
| `role` | string | Роль пользователя, для события всегда `user`. |

**Пример JSON:**

```json
{
  "event_id": "7a5b0b35-95db-4ab4-9fb1-07f02eac36b1",
  "event_type": "user.created",
  "occurred_at": "2026-05-23T12:00:00Z",
  "producer": "user_api_service",
  "actor": {
    "user_id": "64f000000000000000000011",
    "email": "ivan@gmail.com",
    "role": "user"
  },
  "payload": {
    "user_id": "64f000000000000000000011",
    "login": "ivan.ivanov",
    "first_name": "Иван",
    "last_name": "Иванов",
    "email": "ivan@gmail.com",
    "role": "user"
  }
}
```

## `admin.created`

**Когда возникает:** после успешного создания администратора через `POST /api/v1/admin/create`.

**Producer:** `user_api_service`.

**Consumers:** `notification_service`.

**Routing key:** `admin.created`.

**Delivery guarantee:** `at-least-once`.

**Payload:**

| Поле | Тип | Описание |
|---|---|---|
| `user_id` | string | MongoDB ObjectId созданного администратора в строковом виде. |
| `login` | string | Логин администратора. |
| `first_name` | string | Имя администратора. |
| `last_name` | string | Фамилия администратора. |
| `email` | string | Email администратора. |
| `role` | string | Роль пользователя, для события всегда `admin`. |

**Пример JSON:**

```json
{
  "event_id": "9465f8b2-5f19-4102-a89b-7df202d173c5",
  "event_type": "admin.created",
  "occurred_at": "2026-05-23T12:01:00Z",
  "producer": "user_api_service",
  "actor": {
    "user_id": "64f000000000000000000012",
    "email": "admin@admin.ru",
    "role": "admin"
  },
  "payload": {
    "user_id": "64f000000000000000000012",
    "login": "admin.user",
    "first_name": "Иван",
    "last_name": "Админов",
    "email": "admin@admin.ru",
    "role": "admin"
  }
}
```

## `user.logged_in`

**Когда возникает:** после успешной авторизации через `POST /api/v1/login`.

**Producer:** `user_api_service`.

**Consumers:** `notification_service`.

**Routing key:** `user.logged_in`.

**Delivery guarantee:** `at-least-once`.

**Payload:**

| Поле | Тип | Описание |
|---|---|---|
| `user_id` | string | MongoDB ObjectId пользователя. |
| `login` | string | Логин пользователя. |
| `email` | string | Email пользователя. |
| `role` | string | Роль пользователя. |

**Пример JSON:**

```json
{
  "event_id": "46579b36-26e8-4adf-a5d4-3e6f63e1bdf0",
  "event_type": "user.logged_in",
  "occurred_at": "2026-05-23T12:02:00Z",
  "producer": "user_api_service",
  "actor": {
    "user_id": "64f000000000000000000011",
    "email": "ivan@gmail.com",
    "role": "user"
  },
  "payload": {
    "user_id": "64f000000000000000000011",
    "login": "ivan.ivanov",
    "email": "ivan@gmail.com",
    "role": "user"
  }
}
```

## `product.added`

**Когда возникает:** после успешного добавления товара на склад через `POST /api/v1/product/add`.

**Producer:** `warehouse_api_service`.

**Consumers:** `notification_service`.

**Routing key:** `product.added`.

**Delivery guarantee:** `at-least-once`.

**Payload:**

| Поле | Тип | Описание |
|---|---|---|
| `product_id` | integer | Внешний id товара из API-запроса. |
| `name` | string | Название товара. |
| `quantity` | integer | Текущий остаток после добавления карточки товара. Начальное значение `0`. |
| `owner_id` | string | MongoDB ObjectId владельца склада в строковом виде. |

**Пример JSON:**

```json
{
  "event_id": "6f88fe03-50e8-492d-b8a7-20e64030e81f",
  "event_type": "product.added",
  "occurred_at": "2026-05-23T12:03:00Z",
  "producer": "warehouse_api_service",
  "actor": {
    "user_id": "64f000000000000000000011",
    "email": "ivan@gmail.com",
    "role": "user"
  },
  "payload": {
    "product_id": 1,
    "name": "Ноутбук Lenovo ThinkPad",
    "quantity": 0,
    "owner_id": "64f000000000000000000011"
  }
}
```

## `product.receipt_created`

**Когда возникает:** после успешного создания поступления товара через `POST /api/v1/receipt/create`.

**Producer:** `warehouse_api_service`.

**Consumers:** `notification_service`.

**Routing key:** `product.receipt_created`.

**Delivery guarantee:** `at-least-once`.

**Payload:**

| Поле | Тип | Описание |
|---|---|---|
| `product_name` | string | Название товара. |
| `quantity` | integer | Количество поступивших единиц товара. |
| `current_quantity` | integer | Остаток после поступления. |
| `owner_id` | string | MongoDB ObjectId владельца склада в строковом виде. |
| `receipt` | object | Краткая запись поступления в формате текущего API. |

**Пример JSON:**

```json
{
  "event_id": "08c34ace-2303-40f2-ac49-04ce5f78d97d",
  "event_type": "product.receipt_created",
  "occurred_at": "2026-05-23T12:04:00Z",
  "producer": "warehouse_api_service",
  "actor": {
    "user_id": "64f000000000000000000011",
    "email": "ivan@gmail.com",
    "role": "user"
  },
  "payload": {
    "product_name": "Ноутбук Lenovo ThinkPad",
    "quantity": 10,
    "current_quantity": 10,
    "owner_id": "64f000000000000000000011",
    "receipt": {
      "name": "Ноутбук Lenovo ThinkPad",
      "quantity": 10,
      "time": "23.05.2026 12:04:00"
    }
  }
}
```

## `product.written_off`

**Когда возникает:** после успешного списания товара со склада через `POST /api/v1/product/write_off`.

**Producer:** `warehouse_api_service`.

**Consumers:** `notification_service`.

**Routing key:** `product.written_off`.

**Delivery guarantee:** `at-least-once`.

**Payload:**

| Поле | Тип | Описание |
|---|---|---|
| `product_name` | string | Название товара. |
| `written_off_quantity` | integer | Количество списанных единиц товара. |
| `current_quantity` | integer | Остаток после списания. |
| `owner_id` | string | MongoDB ObjectId владельца склада в строковом виде. |

**Пример JSON:**

```json
{
  "event_id": "f3fcaa88-57ed-4521-9d56-a2a21ab37f64",
  "event_type": "product.written_off",
  "occurred_at": "2026-05-23T12:05:00Z",
  "producer": "warehouse_api_service",
  "actor": {
    "user_id": "64f000000000000000000011",
    "email": "ivan@gmail.com",
    "role": "user"
  },
  "payload": {
    "product_name": "Ноутбук Lenovo ThinkPad",
    "written_off_quantity": 2,
    "current_quantity": 8,
    "owner_id": "64f000000000000000000011"
  }
}
```

## Дополнительные события для дальнейшего развития

Эти события описаны как возможное расширение, но не реализованы в коде, потому что для них не требуются новые обязательные эндпоинты по заданию:

| Событие | Когда может возникать | Возможный consumer |
|---|---|---|
| `product.low_stock_detected` | После поступления или списания, если остаток стал ниже заданного порога. | `notification_service`, `analytics_service`, `stock_monitor_service` |
| `product.out_of_stock_detected` | После списания, если остаток стал равен `0`. | `notification_service`, `stock_monitor_service` |
