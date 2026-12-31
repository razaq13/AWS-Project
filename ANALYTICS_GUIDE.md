# ANALYTICS GUIDE — Metrics, Calculations & DynamoDB Strategy

**Module:** `backend/app/services/analytics_service.py` & `backend/app/routes/analytics_routes.py`  
**Frontend Dashboard:** `/admin/analytics` ([`AdminAnalytics.jsx`](./frontend/src/pages/admin/AdminAnalytics.jsx))  
**Access Control:** Strictly restricted to `ADMIN` role (`@role_required("ADMIN")`)

---

## 1. Metric Definitions & Formulas

| Metric | Formula & Inclusion Rules | Missing / Unavailable Data Handling |
|---|---|---|
| **Total Orders** | Count of all orders in `created_at` UTC date window | Returns `0` |
| **Completed Orders** | Count of orders with `order_status == "DELIVERED"` | Returns `0` |
| **Pending / Active Pipeline** | Count of orders in `PENDING`, `PLACED`, `ACCEPTED`, `PREPARING`, `READY_FOR_PICKUP` | Returns `0` |
| **Cancelled / Rejected Orders** | Count of orders in `CANCELLED` or `REJECTED` | Returns `0` |
| **Gross Order Value** | Sum of `total_amount` for qualifying orders (**excludes `CANCELLED` & `REJECTED`**). *Explicitly labelled as Order Value (COD / demo checkout), not audited live payment-gateway revenue.* | Returns `0.0` |
| **Average Order Value (AOV)** | `Gross Order Value / Qualifying Order Count` | Returns `null` (`Unavailable`) when qualifying count is `0` |
| **Order Completion Rate (%)** | `(Completed Orders / Total Orders) × 100` | Returns `null` (`Unavailable` / `N/A`) when `Total Orders == 0` |
| **Delivery Duration (Minutes)** | `(delivered_at - picked_up_at) / 60` across deliveries with valid `picked_up_at` and `delivered_at` where `delivered_at >= picked_up_at` | Records missing timestamps are skipped; returns `null` (`Unavailable`) when sample size is `0` |
| **Repeat Customers** | Distinct `customer_id`s with `>= 2` non-cancelled orders in window | Returns `0` |

---

## 2. DynamoDB Query Strategy & Caching

- **Zero Table Scans:**
  - Orders are queried via `status-orders-index` (`PK = order_status`, `SK = created_at BETWEEN start_iso AND end_iso`).
  - Users/Customers/Delivery Partners are queried via `role-index` (`PK = role`, optional `SK = created_at BETWEEN ...`).
  - Deliveries are queried per partner via `partner-deliveries-index` (`PK = delivery_partner_id`, `SK = assigned_at BETWEEN ...`).
- **Response Caching:** Overview analytics cache responses for 20 seconds in non-test environments (`_ANALYTICS_CACHE`), keeping repeat dashboard loads fast without impacting customer ordering paths.
- **Idempotent Event Aggregation:** `IdempotentOrderRollup` deduplicates duplicate event IDs via `_processed_events` before accumulating daily totals.

---

## 3. Date Range Filtering & CSV Security

- **Date Presets:** `today`, `7d`, `30d`, `90d`, and `custom` (`start_date`, `end_date` using UTC `YYYY-MM-DD`, capped at 366 days). Invalid formats or reversed boundaries (`start_date > end_date`) return HTTP `422`.
- **CSV Export Safety:** `GET /api/admin/analytics/export?type=orders|restaurants|delivery|customers|summary` strips customer PII (emails, phones, street addresses) and passes every cell through `sanitize_csv_cell()`, prepending `'` to values beginning with `=`, `+`, `-`, `@`, `\t`, or `\r` to prevent spreadsheet formula injection.

---

## 4. Honest Data Limitations

1. **No Live Payment Settlement:** Because real payment gateway integration is disabled (COD / demo methods only), order value totals represent checkout values rather than bank-reconciled revenue.
2. **Delivery Duration Coverage:** Legacy or manually seeded records lacking both `picked_up_at` and `delivered_at` are excluded from the duration average rather than guessed as zero.
