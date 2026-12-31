# API DOCUMENTATION — CraveCloud REST API (Actual Implemented Routes)

**Base URL:** `/api` (proxied locally via Vite to `http://127.0.0.1:5000/api`, or via Nginx on EC2)  
**Content-Type:** `application/json`  
**Authentication:** HttpOnly JWT Cookies (`access_token_cookie`, `refresh_token_cookie`) + `X-CSRF-TOKEN` header for mutating requests, OR `Authorization: Bearer <access_token>`  
**Total Registered:** **15 Flask Blueprints / 83 URL Routes**

> **Test & Release References:** [Phase 16 Test Report](./docs/test-report.md) · [Known Issues](./docs/known-issues.md) · [Deployment Checklist](./docs/deployment-checklist.md)

---

## 1. Standard Response & Error Format

**Success:**
```json
{
  "success": true,
  "message": "Operation completed successfully",
  "data": {}
}
```

**Error:**
```json
{
  "success": false,
  "code": "FORBIDDEN",
  "message": "You do not have permission to perform this action.",
  "errors": {}
}
```

---

## 2. Health & System (`health_bp`, `/api`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Public | Liveness probe (`{ "status": "ok" }`) |
| `GET` | `/api/health/ready` | Public | DynamoDB readiness check via `DescribeTable` on `USERS_TABLE` (returns `503` if unreachable; sanitized) |
| `GET` | `/api/version` | Public | Application name, version, and environment |

---

## 3. Authentication (`auth_bp`, `/api/auth`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/auth/register/customer` | Public | Register `CUSTOMER` (`name`, `email`, `phone`, `address`, `password`, `confirm_password`) |
| `POST` | `/api/auth/register/restaurant` | Public | Register `RESTAURANT` owner + kitchen (`owner_name`, `restaurant_name`, `restaurant_address`, `cuisine`, `phone`, `email`, `password`, `confirm_password`, optional `description`) |
| `POST` | `/api/auth/register/delivery` | Public | Register `DELIVERY_PARTNER` (`name`, `email`, `phone`, `address`, `password`, `confirm_password`) |
| `POST` | `/api/auth/login` | Public | Authenticate (`email`, `password`); sets HttpOnly cookies + returns `user` & `access_token` |
| `POST` | `/api/auth/refresh` | Refresh JWT | Issue new access token & cookie |
| `POST` | `/api/auth/logout` | Access JWT | Revoke JTI and clear JWT cookies |
| `GET` | `/api/auth/me` | Access JWT | Return current sanitized user |

*(Public `ADMIN` registration is intentionally blocked; provision admins via `python -m scripts.create_admin`.)*

---

## 4. Users (`user_bp`, `/api/users`)

| Method | Endpoint | Auth | Role | Description |
| --- | --- | --- | --- | --- |
| `GET` | `/api/users` | Access JWT | Auth (scoped) | List users (filtered by optional `?role=`) |
| `GET` | `/api/users/profile` | Access JWT | Any | Get own profile (`user_id` tampering blocked) |
| `PUT` | `/api/users/profile` | Access JWT | Any | Update `name`, `phone`, `address`, `vehicle`, `is_available` (`role` tampering rejected) |

---

## 5. Restaurants (`restaurant_bp` `/api/restaurants`, `owner_restaurant_bp` `/api/restaurant`)

| Method | Endpoint | Auth | Role | Description |
| --- | --- | --- | --- | --- |
| `GET` | `/api/restaurants` | Public | Any | Browse active kitchens (`?cuisine=&search=&is_open=&limit=&cursor=`) |
| `GET` | `/api/restaurants/<restaurant_id>` | Public | Any | Get restaurant details |
| `POST` | `/api/restaurants` | Access JWT | `RESTAURANT` | Create restaurant (enforces 1 per owner; `409` on duplicate) |
| `PUT` | `/api/restaurants/<restaurant_id>` | Access JWT | `RESTAURANT` | Update owned restaurant |
| `PATCH` | `/api/restaurants/<restaurant_id>/status` | Access JWT | `RESTAURANT` | Toggle `{ "is_open": true|false }` |
| `DELETE` | `/api/restaurants/<restaurant_id>` | Access JWT | `RESTAURANT` | Delete owned restaurant |
| `GET` | `/api/restaurant/dashboard` | Access JWT | `RESTAURANT` | Owner dashboard summary & metrics |
| `GET` | `/api/restaurant/orders` | Access JWT | `RESTAURANT` | Owner orders (`?status=&limit=&cursor=`; safe `_parse_limit`) |
| `GET` | `/api/restaurant/menu` | Access JWT | `RESTAURANT` | Owner full menu (`?category=&search=&limit=&cursor=`) |

---

## 6. Menu (`menu_bp`, `/api`)

| Method | Endpoint | Auth | Role | Description |
| --- | --- | --- | --- | --- |
| `GET` | `/api/restaurants/<restaurant_id>/menu` | Public | Any | List menu items (`?category=&search=&available_only=true&limit=&cursor=`) |
| `POST` | `/api/restaurants/<restaurant_id>/menu` | Access JWT | `RESTAURANT` | Add dish (`food_name`, `category`, `price`, optional `description`, `image_url`, `availability`, `availability_status`) |
| `GET` | `/api/menu/<menu_id>` | Public | Any | Get single menu item |
| `PUT` | `/api/menu/<menu_id>` | Access JWT | `RESTAURANT` | Update owned menu item |
| `PATCH` | `/api/menu/<menu_id>/availability` | Access JWT | `RESTAURANT` | Update `availability` / `availability_status` (`AVAILABLE`, `UNAVAILABLE`, `OUT_OF_STOCK`) |
| `DELETE` | `/api/menu/<menu_id>` | Access JWT | `RESTAURANT` | Delete owned menu item |

---

## 7. Cart, Checkout & Orders (`cart_bp`, `checkout_bp`, `order_bp`)

| Method | Endpoint | Auth | Role | Description |
| --- | --- | --- | --- | --- |
| `GET` | `/api/cart` | Access JWT | `CUSTOMER` | Get persisted cart |
| `POST` | `/api/cart/items` | Access JWT | `CUSTOMER` | Add available item (`menu_id`, optional `restaurant_id`, `quantity` `1..50`; `409` on cross-restaurant) |
| `PUT` | `/api/cart/items/<item_id>` | Access JWT | `CUSTOMER` | Update item quantity (`1..50`) |
| `DELETE` | `/api/cart/items/<item_id>` | Access JWT | `CUSTOMER` | Remove single item |
| `DELETE` | `/api/cart` | Access JWT | `CUSTOMER` | Clear cart |
| `POST` | `/api/checkout/preview` | Access JWT | `CUSTOMER` | Server-computed `subtotal`, `delivery_fee`, `tax_amount`, `total_amount` |
| `POST` | `/api/orders` | Access JWT | `CUSTOMER` | Place order from cart or explicit `items[]`; supports `Idempotency-Key` header; atomic cart clear; sets `order_status = "PENDING"` |
| `GET` | `/api/orders/my-orders` | Access JWT | `CUSTOMER` | Customer orders newest-first (`?status=&limit=&cursor=`) |
| `GET` | `/api/orders` | Access JWT | Any role (scoped) | Scoped list; for `DELIVERY_PARTNER`, unassigned `READY_FOR_PICKUP` orders have customer PII stripped (Phase 16 fix) |
| `GET` | `/api/orders/<order_id>` | Access JWT | Participant | Order details; strips customer PII for unassigned delivery partners |
| `PUT` | `/api/orders/<order_id>/status` | Access JWT | `CUSTOMER` / `RESTAURANT` | Customer: `CANCELLED` (while `PENDING`/`PLACED`). Restaurant: `ACCEPTED`, `REJECTED`, `PREPARING`, `READY_FOR_PICKUP`, `CANCELLED`. Cancelling a `PAID` order sets `payment_status = "REFUND_PENDING"` (Phase 16 fix) |

---

## 8. Payments (`payment_bp`, `/api/payments` — Razorpay)

> When `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` are unset, online payment endpoints return `503` without simulating payment. COD requires no gateway keys.

| Method | Endpoint | Auth | Role | Description |
| --- | --- | --- | --- | --- |
| `GET` | `/api/payments/config` | Public | Any | Public gateway status (`online_payments_enabled`, `mode`, `supported_methods`, never exposes secrets) |
| `POST` | `/api/payments/upi/collect` | Access JWT | `CUSTOMER` | Initiate Razorpay UPI collect (`order_id`, `upi_id`) |
| `POST` | `/api/payments/card/initiate` | Access JWT | `CUSTOMER` | Create Razorpay order for card checkout (`order_id`) |
| `POST` | `/api/payments/verify` | Access JWT | `CUSTOMER` | Verify HMAC-SHA256 payment signature (`order_id`, `razorpay_order_id`, `razorpay_payment_id`, `razorpay_signature`) |
| `GET` | `/api/payments/orders/<order_id>/status` | Access JWT | Owner / `ADMIN` | Fetch/poll payment status |
| `POST` | `/api/payments/webhook/razorpay` | HMAC Header | Razorpay | Verify `X-Razorpay-Signature`, update `payment.captured`/`payment.failed` (`400` on malformed JSON — Phase 16 fix) |

---

## 9. Delivery (`partner_delivery_bp` `/api/delivery`, legacy `delivery_bp` `/api/deliveries`)

| Method | Endpoint | Auth | Role | Description |
| --- | --- | --- | --- | --- |
| `GET` | `/api/delivery/dashboard` | Access JWT | `DELIVERY_PARTNER` | Profile, counts (`available`, `active`, `completed`), recent activity |
| `GET` | `/api/delivery/available` | Access JWT | `DELIVERY_PARTNER` | Unassigned `READY_FOR_PICKUP` orders (customer PII masked pre-assignment) |
| `POST` | `/api/delivery/<order_id>/accept` | Access JWT | `DELIVERY_PARTNER` | Atomic claim transaction (`409` on double-claim) |
| `GET` | `/api/delivery/my-deliveries` | Access JWT | `DELIVERY_PARTNER` | Partner deliveries (`?status=&limit=&cursor=`) |
| `GET` | `/api/delivery/<order_id>` | Access JWT | `DELIVERY_PARTNER` | Delivery detail & `status_history` |
| `PATCH` | `/api/delivery/<order_id>/status` | Access JWT | `DELIVERY_PARTNER` | Transition `ASSIGNED -> PICKED_UP -> IN_TRANSIT|OUT_FOR_DELIVERY -> DELIVERED` (auto-marks COD `PAID`) |
| `GET` | `/api/deliveries` | Access JWT | `DELIVERY_PARTNER` | Legacy list deliveries endpoint |
| `POST` | `/api/deliveries/assign` | Access JWT | `DELIVERY_PARTNER` | Legacy assign delivery endpoint |
| `PUT` | `/api/deliveries/<delivery_id>/status` | Access JWT | `DELIVERY_PARTNER` | Legacy status update endpoint |

---

## 10. Notifications (`notification_bp`, `/api/notifications`)

| Method | Endpoint | Auth | Role | Description |
| --- | --- | --- | --- | --- |
| `GET` | `/api/notifications` | Access JWT | Any | Own notifications (`?unread_only=&limit=&cursor=`) + `unread_count` |
| `GET` | `/api/notifications/unread-count` | Access JWT | Any | Unread badge count |
| `PATCH` | `/api/notifications/<notification_id>/read` | Access JWT | Owner | Mark one read (`403` for other users) |
| `PATCH` | `/api/notifications/read-all` | Access JWT | Any | Mark all own notifications read |
| `GET` | `/api/notifications/preferences` | Access JWT | Any | Get `enabled`, `order_updates`, `delivery_updates` |
| `PUT` | `/api/notifications/preferences` | Access JWT | Any | Update mute preferences |
| `POST` | `/api/notifications/test` | Access JWT | Any | Write in-app `DEVELOPMENT_PLACEHOLDER` item (does not publish to SNS) |

---

## 11. Admin & Analytics (`admin_bp` `/api/admin`, `analytics_bp` `/api/admin/analytics`)

All endpoints require `@role_required("ADMIN")`.

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/admin/dashboard` | Platform totals, recent orders, recent audit logs |
| `GET` | `/api/admin/users`, `/api/admin/users/<user_id>` | List/inspect sanitized users |
| `PATCH` | `/api/admin/users/<user_id>/status` | `ACTIVE` / `SUSPENDED` (blocks self-lockout; logs audit) |
| `GET` | `/api/admin/restaurants`, `/api/admin/restaurants/<restaurant_id>` | List/inspect all kitchens incl. suspended |
| `PATCH` | `/api/admin/restaurants/<restaurant_id>/status` | Activate/suspend kitchen (preserves history) |
| `GET` | `/api/admin/delivery-partners`, `/api/admin/delivery-partners/<partner_id>` | List/inspect delivery partners & counts |
| `PATCH` | `/api/admin/delivery-partners/<partner_id>/status` | Activate/suspend partner |
| `GET` | `/api/admin/orders`, `/api/admin/orders/<order_id>` | Read-only order monitoring |
| `GET` | `/api/admin/audit-logs` | Append-only audit trail |
| `GET` | `/api/admin/settings` | Non-secret runtime settings |
| `GET` | `/api/admin/analytics/overview` | Totals, Gross Order Value, AOV, completion rate (`?range=today|7d|30d|90d|custom&start_date=&end_date=`) |
| `GET` | `/api/admin/analytics/orders` | Order trends (`?group_by=day|week|month`) & status distribution |
| `GET` | `/api/admin/analytics/revenue` | Gross Order Value trends & AOV |
| `GET` | `/api/admin/analytics/restaurants` | Restaurant performance ranking |
| `GET` | `/api/admin/analytics/delivery` | Delivery counts & avg duration (`null` when timestamps missing) |
| `GET` | `/api/admin/analytics/customers` | Anonymized customer registration & repeat-buyer metrics |
| `GET` | `/api/admin/analytics/export` | Formula-injection-safe CSV export (`?type=summary|orders|restaurants|delivery|customers`) |

---

## 12. Authorization Matrix Summary

| Action | Customer | Restaurant | Delivery Partner | Admin |
| --- | :---: | :---: | :---: | :---: |
| Browse public kitchens & menus | Yes | Yes | Yes | Yes |
| Cart / Checkout / Place order | Yes | No | No | No |
| Cancel own pending order | Yes | No | No | No |
| Manage restaurant & menu | No | Own only | No | Suspend/Activate |
| Accept / Prepare / Mark ready | No | Own kitchen | No | Read-only |
| Claim & update deliveries | No | No | Assigned only (PII hidden pre-accept) | Read-only |
| Notifications | Own only | Own only | Own only | Own only |
| Governance, audit logs & BI analytics | No | No | No | Yes |

---

## 13. Running Automated Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
See [docs/test-report.md](./docs/test-report.md) for the exact Phase 16 results (**62/62 effective passing**) and unexecuted tests.
