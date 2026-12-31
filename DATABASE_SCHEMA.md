# DATABASE SCHEMA — Amazon DynamoDB Design

**Platform:** Next-Gen Online Food Delivery Platform  
**Database Engine:** Amazon DynamoDB (Production) / DynamoDB Local & Moto (Development & Testing)  
**Default Region:** `ap-south-1` (configurable via `AWS_REGION`)  

---

## 1. Design Principles

1. **Zero Table Scans in Normal Operations:** Every read path uses `GetItem` or `Query` against primary keys or Global Secondary Indexes (GSIs).
2. **Atomic Email Uniqueness:** `FoodDelivery_Users` uses a 2-item DynamoDB `transact_write_items` transaction placing an email reservation sentinel (`user_id = "EMAIL#<lowercase_email>"`) with `ConditionExpression="attribute_not_exists(user_id)"` alongside the user record.
3. **Atomic Multi-Table Transactions:** Restaurant owner signup (User + Restaurant + Email Lock), atomic Order Placement (`Orders` + Idempotency Lock + deleting `FoodDelivery_Carts`), and Delivery assignment/status synchronization (Deliveries + Orders) execute inside DynamoDB transactions.
4. **Numeric Precision:** Prices, subtotals, delivery fees, and totals are stored as DynamoDB `Number` (`Decimal` via `to_dynamodb` / `from_dynamodb`).
5. **Cursor Pagination:** Repository queries support `Limit` + opaque base64-encoded `ExclusiveStartKey` (`next_cursor`, `has_more`).

---

## 2. Implemented DynamoDB Tables (`app/aws/schema.py`)

### 2.1 `FoodDelivery_Users` (`USERS_TABLE`)

- **Partition Key (PK):** `user_id` (`S`)
- **Attributes:** `user_id`, `email`, `name`, `phone`, `password_hash`, `role` (`CUSTOMER` | `RESTAURANT` | `DELIVERY_PARTNER`), `address`, `account_status` (`ACTIVE`), `created_at`, `updated_at`
- **Global Secondary Indexes:**
  - `email-index` — PK: `email` (`S`), Projection: `ALL` (login lookup)
  - `role-index` — PK: `role` (`S`), SK: `created_at` (`S`), Projection: `ALL`

### 2.2 `FoodDelivery_Restaurants` (`RESTAURANTS_TABLE`)

- **Partition Key (PK):** `restaurant_id` (`S`)
- **Attributes:** `restaurant_id`, `owner_id`, `restaurant_name`, `description`, `address`, `cuisine`, `cuisine_lower`, `image_url`, `is_open` (`BOOL`), `entity_type` (`"RESTAURANT"`), `created_at`, `updated_at`
- **Global Secondary Indexes:**
  - `owner-index` — PK: `owner_id` (`S`), SK: `created_at` (`S`), Projection: `ALL`
  - `entity-created-index` — PK: `entity_type` (`S`), SK: `created_at` (`S`), Projection: `ALL`
  - `cuisine-index` — PK: `cuisine_lower` (`S`), SK: `created_at` (`S`), Projection: `ALL`

### 2.3 `FoodDelivery_Menus` (`MENUS_TABLE`)

- **Partition Key (PK):** `restaurant_id` (`S`)
- **Sort Key (SK):** `menu_id` (`S`)
- **Attributes:** `restaurant_id`, `menu_id`, `food_name`, `description`, `category`, `category_lower`, `price` (`N`), `image_url`, `availability` (`BOOL`), `created_at`, `updated_at`
- **Global Secondary Indexes:**
  - `menu-id-index` — PK: `menu_id` (`S`), Projection: `ALL`
  - `category-index` — PK: `category_lower` (`S`), SK: `created_at` (`S`), Projection: `ALL`

### 2.4 `FoodDelivery_Orders` (`ORDERS_TABLE`)

- **Partition Key (PK):** `order_id` (`S`)
  - Customer orders use `ord_<hex>`.
  - Order idempotency locks use sentinel items `order_id = "IDEMP#<customer_id>#<idempotency_key>"` (mapping to the created `target_order_id`) stored transactionally with `attribute_not_exists(order_id)` inside `Orders`.
- **Attributes:** `order_id`, `customer_id`, `restaurant_id`, `restaurant_name`, `restaurant_address`, `customer_name`, `customer_phone`, `delivery_partner_id` *(sparse, omitted when unassigned)*, `items` *(full purchase-time snapshot including `menu_id`, `food_name`, `unit_price`, `quantity`, `line_total`)*, `subtotal` (`N`), `delivery_fee` (`N`), `tax_rate` (`N`), `tax_amount` (`N`), `total_amount` (`N`), `delivery_address`, `order_status` *(new orders start at `PENDING`; `PLACED` supported for seeded/backward compatibility)*, `payment_method`, `payment_status`, `created_at`, `updated_at`
- **Global Secondary Indexes:**
  - `customer-orders-index` — PK: `customer_id` (`S`), SK: `created_at` (`S`), Projection: `ALL` (`ScanIndexForward=False` returns newest-first order history)
  - `restaurant-orders-index` — PK: `restaurant_id` (`S`), SK: `created_at` (`S`), Projection: `ALL`
  - `delivery-partner-orders-index` *(sparse)* — PK: `delivery_partner_id` (`S`), SK: `created_at` (`S`), Projection: `ALL`
  - `status-orders-index` — PK: `order_status` (`S`), SK: `created_at` (`S`), Projection: `ALL`

### 2.5 `FoodDelivery_Deliveries` (`DELIVERIES_TABLE`)

- **Partition Key (PK):** `delivery_id` (`S`)
- **Attributes:** `delivery_id`, `order_id`, `delivery_partner_id`, `pickup_status`, `delivery_status` (`ASSIGNED`, `PICKED_UP`, `IN_TRANSIT`, `OUT_FOR_DELIVERY`, `DELIVERED`), `pickup_address`, `delivery_address`, `assigned_at`, `picked_up_at`, `in_transit_at`, `delivered_at`, `status_history` *(append-only transition log)*
- **Global Secondary Indexes:**
  - `order-delivery-index` — PK: `order_id` (`S`), Projection: `ALL`
  - `partner-deliveries-index` — PK: `delivery_partner_id` (`S`), SK: `assigned_at` (`S`), Projection: `ALL`

### 2.6 `FoodDelivery_Carts` (`CARTS_TABLE`)

- **Partition Key (PK):** `customer_id` (`S`)
- **Attributes:** `customer_id`, `restaurant_id` *(enforces single-restaurant cart)*, `items` *(`[{"menu_id": S, "quantity": N}]` — prices always resolved server-side from `FoodDelivery_Menus`)*, `created_at`, `updated_at`
- **Access Patterns:**
  - `GetItem` by `customer_id`: Fetch authenticated customer cart.
  - `PutItem` by `customer_id`: Add/update/remove cart items.
  - `DeleteItem` by `customer_id` inside `TransactWriteItems` on order placement or `DELETE /api/cart`.

### 2.7 `FoodDelivery_Notifications` (`NOTIFICATIONS_TABLE`)

- **Partition Key (PK):** `notification_id` (`S`)
  - Recipient notifications use `NOTIF-<hex>`.
  - Transactional SNS outbox locks use `OUTBOX#<event_id>` with `ConditionExpression="attribute_not_exists(notification_id)"` inside `TransactWriteItems` alongside recipient items to prevent duplicate SNS fan-out.
- **Attributes:** `notification_id`, `user_id`, `event_id`, `event_type`, `order_id`, `title`, `message`, `channel`, `is_read` (`BOOL`), `read_at`, `outbox_status` *(`PENDING` | `PUBLISHED` | `FAILED` | `DISABLED` on outbox items)*, `sns_message_id`, `attempts`, `last_error`, `created_at`
- **Global Secondary Indexes:**
  - `user-notifications-index` — PK: `user_id` (`S`), SK: `created_at` (`S`), Projection: `ALL`
  - `outbox-status-index` — PK: `outbox_status` (`S`), SK: `created_at` (`S`), Projection: `ALL`

### 2.8 `FoodDelivery_AuditLogs` (`AUDIT_LOGS_TABLE`)

- **Partition Key (PK):** `audit_id` (`S`) (`AUD-<hex>`)
- **Attributes:** `audit_id`, `entity_type` (`"AUDIT_LOG"`), `admin_id`, `admin_email`, `action`, `target_type` (`USER` | `RESTAURANT` | `DELIVERY_PARTNER`), `target_id`, `previous_value`, `new_value`, `reason`, `result` (`SUCCESS` | `FAILED`), `created_at`
- **Global Secondary Indexes:**
  - `entity-created-index` — PK: `entity_type` (`S`), SK: `created_at` (`S`), Projection: `ALL` (`ScanIndexForward=False` -> paginated newest-first audit log)
  - `admin-created-index` — PK: `admin_id` (`S`), SK: `created_at` (`S`), Projection: `ALL`
- **Immutability & Retention:** Append-only via `put_item` (`ConditionExpression="attribute_not_exists(audit_id)"`). No update or delete APIs are exposed. Recommend enabling DynamoDB TTL or periodic cold archive to S3 if long-term compliance retention exceeds table quotas.

### 2.9 Analytics Range Queries (No New Data Warehouse Table Required)

Phase 13 analytics reuse existing GSIs natively with UTC `BETWEEN` range conditions (`status-orders-index` on `Orders`, `role-index` on `Users`, `entity-created-index` on `Restaurants`, `partner-deliveries-index` on `Deliveries`), avoiding full-table scans without adding redundant warehouse tables (see [`ANALYTICS_GUIDE.md`](./ANALYTICS_GUIDE.md)).

---

## 3. CLI Management Scripts (`backend/scripts/`)

- `python -m scripts.create_tables` — Idempotently provisions all 8 tables + GSIs and waits until `ACTIVE`.
- `python -m scripts.create_admin --email <email> --name "<name>" --phone "<phone>"` — Securely provisions an `ADMIN` account (never exposed publicly).
- `python -m scripts.seed_data` — Seeds sample users, restaurants, menu items, and order if not already present.
- `python -m scripts.delete_tables --confirm-delete` — Safely deletes platform tables only when explicitly confirmed.
