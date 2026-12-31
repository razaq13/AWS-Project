# PROJECT REPORT — CraveCloud Online Food Delivery Platform

---

## Title Page

- **Project Title:** CraveCloud — Online Food Delivery Platform Powered by Flask, React, and AWS (EC2, DynamoDB, IAM, and SNS)
- **Degree / Course:** Master of Computer Applications (MCA) — `[Insert College / University Name]`
- **Submitted By:** `[Insert Student Name]` (`[Insert Roll / Registration Number]`)
- **Project Guide:** `[Insert Faculty Mentor Name]`
- **Academic Year:** `[Insert Academic Year]`
- **Deployment Status:** Locally verified (`62/62` tests passing, clean production build); live AWS deployment pending approval.

---

## 1. Abstract

CraveCloud is a cloud-ready, four-role online food delivery platform connecting **Customers**, **Restaurants**, **Delivery Partners**, and **Platform Administrators**. Built with Python **Flask** (15 blueprints, 83 routes), **React 19 + Vite 7 + Tailwind CSS**, **Amazon DynamoDB** (8 tables, 13 GSIs with atomic transactions), **Amazon SNS** (transactional outbox with bounded retries and non-PII payloads), HttpOnly JWT + CSRF authentication, optional **Razorpay** payment integration (UPI/Card with HMAC-SHA256 verification; COD works standalone), and least-privilege **AWS IAM / EC2** deployment artifacts, the platform implements end-to-end ordering, kitchen workflows, concurrency-safe delivery claiming, governance audit logging, and operational BI analytics.

---

## 2. Introduction

Modern food delivery systems coordinate independent actors — customers ordering meals, restaurants managing menus and kitchens, couriers fulfilling pickups/drop-offs, and administrators governing platform operations. CraveCloud models these interactions through a layered backend architecture (Routes → Services → Repositories → AWS Clients) paired with role-protected React dashboards.

---

## 3. Problem Statement

Key engineering challenges addressed by CraveCloud:
1. Enforcing strict horizontal and vertical authorization across four roles.
2. Preventing client-side price tampering, duplicate order submissions, and inconsistent cart states.
3. Preventing concurrent double-claiming of ready deliveries by multiple partners.
4. Protecting customer contact PII before a delivery partner accepts an order.
5. Isolating external notification (AWS SNS) failures so orders are never falsely reported as failed.
6. Eliminating routine full-table DynamoDB scans and hardcoded cloud credentials.

---

## 4. Objectives

1. Implement dedicated portals for `CUSTOMER`, `RESTAURANT`, `DELIVERY_PARTNER`, and `ADMIN` secured with JWT + RBAC.
2. Design 8 DynamoDB tables and 13 GSIs using `PAY_PER_REQUEST` billing and conditional `TransactWriteItems`.
3. Provide authoritative server-side cart/checkout pricing, `Idempotency-Key` order deduplication, and atomic cart clearing.
4. Integrate AWS SNS via a DynamoDB transactional outbox with non-PII payloads and retry recovery.
5. Deliver admin governance, immutable audit logging, UTC date-range analytics, formula-safe CSV exports, and production EC2/IAM deployment artifacts.

---

## 5. Existing System

Typical student or legacy prototypes suffer from:
- Shared dashboards or client-side role checks without backend ownership enforcement.
- Client-trusted order totals and non-atomic order/cart updates.
- Race conditions on delivery assignment and exposed customer addresses before acceptance.
- Embedded AWS keys in source files instead of EC2 IAM instance profiles.

---

## 6. Proposed System

CraveCloud introduces:
- Server-authoritative carts, checkout previews, and purchase-time item/price snapshots.
- Conditional DynamoDB transactions for unique emails, idempotent orders, atomic delivery claims, and outbox deduplication.
- Pre-assignment PII masking across **both** `/api/delivery/available` and `/api/orders` endpoints.
- Non-fatal SNS outbox publishing with bounded exponential retries and user opt-out preferences.
- Least-privilege IAM JSON policies (`DescribeTable`, scoped table/GSI CRUD, `sns:Publish` only) and Gunicorn/Nginx/systemd deployment scripts.

---

## 7. Requirements

### Software Requirements
- **Backend:** Python 3.10+ (verified on 3.13.3), Flask 3.1, Flask-JWT-Extended 4.7, Flask-CORS 5.0, Flask-Limiter 3.10, Marshmallow 3.26, Boto3 1.37, Gunicorn 23.0 (Linux/EC2), Pytest 8.3, Moto 5.1.
- **Frontend:** Node.js 18+/20+, React 19, Vite 7, Tailwind CSS 3, React Router 7, Axios, Lucide React.
- **Cloud / DB:** Amazon DynamoDB (or Moto / DynamoDB Local), Amazon SNS, Ubuntu 24.04 LTS EC2, Nginx, Optional Razorpay merchant account.

### Hardware Baseline
- **Development:** Windows 10/11 or Linux, 8 GB+ RAM.
- **Proposed EC2 Baseline:** `t3.micro` (2 vCPU, 1 GB RAM), 20 GB `gp3` EBS volume (verify regional pricing and Free Tier eligibility before launch).

---

## 8. System Architecture

Detailed Mermaid diagrams are maintained in [docs/architecture-diagrams.md](./docs/architecture-diagrams.md), covering:
- Overall 3-tier system architecture (React SPA → Nginx → Gunicorn/Flask → DynamoDB / SNS / optional Razorpay)
- Customer order workflow sequence
- Restaurant order state machine
- Delivery claiming & tracking sequence
- Admin governance & BI analytics flow
- Proposed AWS EC2 + IAM deployment architecture

---

## 9. Module Descriptions

1. **Authentication & RBAC (`auth_bp`, `user_bp`):** Role-scoped registration, HttpOnly JWT + CSRF cookies, refresh token rotation/shared-promise queuing, logout revocation, profile updates with role-tampering prevention, and CLI admin provisioning (`scripts/create_admin.py`).
2. **Restaurant & Menu (`restaurant_bp`, `owner_restaurant_bp`, `menu_bp`):** Single-restaurant-per-owner rule, open/closed toggle, menu CRUD with `AVAILABLE` / `UNAVAILABLE` / `OUT_OF_STOCK` statuses, kitchen order acceptance & preparation queues.
3. **Cart, Checkout & Orders (`cart_bp`, `checkout_bp`, `order_bp`):** Single-restaurant cart enforcement, server-side totals, `Idempotency-Key` checkout, atomic cart clear, customer cancellation (`REFUND_PENDING` for paid orders), and 15s polling order tracking.
4. **Payments (`payment_bp`, Razorpay):** Public config endpoint, UPI Collect & Card initiation, HMAC-SHA256 signature & webhook verification, marketplace split calculation (`restaurant_payout`, `delivery_partner_payout`, `platform_commission`), safe `503` fallback when unconfigured.
5. **Delivery (`partner_delivery_bp`, `delivery_bp`):** Masked ready-order feed, atomic conditional claim (`409` on double-claim), sequential fulfillment (`ASSIGNED → PICKED_UP → IN_TRANSIT / OUT_FOR_DELIVERY → DELIVERED`), COD auto-mark `PAID`.
6. **Notifications (`notification_bp`, `sns_client.py`):** DynamoDB transactional outbox (`OUTBOX#<event_id>`), duplicate suppression, bounded retries, mute preferences, non-PII SNS payloads, and React `NotificationBell`.
7. **Admin Governance & Analytics (`admin_bp`, `analytics_bp`):** Account suspension with historical preservation, self-lockout protection, append-only audit logs, UTC date-range GSI queries, `GROSS_ORDER_VALUE` vs delivered value tracking, `null`-safe averages, and formula-injection-safe CSV export.

---

## 10. Database Design

See [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md). All 8 tables use `PAY_PER_REQUEST`:
1. `FoodDelivery_Users` (`PK: user_id`; GSIs: `email-index`, `role-index`)
2. `FoodDelivery_Restaurants` (`PK: restaurant_id`; GSIs: `owner-index`, `entity-created-index`, `cuisine-index`)
3. `FoodDelivery_Menus` (`PK: restaurant_id`, `SK: menu_id`; GSIs: `menu-id-index`, `category-index`)
4. `FoodDelivery_Orders` (`PK: order_id`; GSIs: `customer-orders-index`, `restaurant-orders-index`, `delivery-partner-orders-index`, `status-orders-index`)
5. `FoodDelivery_Deliveries` (`PK: delivery_id`; GSIs: `order-delivery-index`, `partner-deliveries-index`)
6. `FoodDelivery_Carts` (`PK: customer_id`)
7. `FoodDelivery_Notifications` (`PK: notification_id`; GSIs: `user-notifications-index`, `outbox-status-index`)
8. `FoodDelivery_AuditLogs` (`PK: audit_id`; GSIs: `entity-created-index`, `admin-created-index`)

---

## 11. Implementation

- **Backend:** 15 Flask blueprints / 83 routes registered in [backend/app/routes/__init__.py](./backend/app/routes/__init__.py), Marshmallow validation, standardized `{ success, message, data }` / `{ success, code, message, errors }` envelopes, `ProxyFix`, and production config validation (`STRICT_PRODUCTION_VALIDATION=true`).
- **Frontend:** 27 lazy/static routed pages across public, auth, customer, restaurant, delivery, and admin portals, Axios client with CSRF injection and shared-promise refresh queuing (`frontend/src/services/api.js`), Vite proxy for same-origin cookies during local development.
- **Local Single-Command Runner:** `npm run dev` ([dev.mjs](./dev.mjs) + [dev_backend.py](./dev_backend.py)) boots Moto DynamoDB, initializes all 8 tables, seeds sample records, provisions a local admin, starts Flask (`5000`), and starts Vite (`5173`).

---

## 12. Cloud Integration

- **Amazon DynamoDB:** Accessed via Boto3 with timeouts, standard retries, and `Decimal` serialization; readiness check uses `DescribeTable` (matching least-privilege IAM).
- **Amazon SNS:** Publishes non-PII JSON event envelopes with `MessageAttributes` (`event_type`, `order_id`, `event_id`). Safe `SNS_ENABLED=false` local default.
- **AWS IAM & EC2:** Secretless access via `cravecloud-ec2-role` Instance Profile (`infra/iam/`), Nginx reverse proxy, Gunicorn loopback binding (`127.0.0.1:5000`), hardened systemd unit, and IP-restricted SSH Security Group (`deploy/`).
- **Actual Cloud Status:** All configuration artifacts are audited locally; **live AWS resources have not been created yet**.

---

## 13. Testing Methodology

- **Automated Backend Pytest (14 modules, Moto-mocked DynamoDB & SNS):** Covers auth/RBAC/IDOR, DynamoDB transactions & error translation, restaurant/menu CRUD, cart/checkout/idempotency, delivery concurrency & PII masking, SNS retry & outbox recovery, Razorpay signature & webhook validation, IAM policy checks, admin governance, BI math, CSV formula safety, and Phase 16 4-role API E2E reconciliation.
- **Frontend Production Build:** `npm run build` (`vite build`).
- **Production WSGI Import Verification:** `APP_ENV=production STRICT_PRODUCTION_VALIDATION=true import wsgi`.
- **Static Hygiene Scan:** Regex check for `TODO`, `FIXME`, hardcoded AWS `AKIA` keys, and `console.log(`.

---

## 14. Actual Test Results (Phase 16 — 2026-12-26)

Full details in [docs/test-report.md](./docs/test-report.md):
- **Baseline backend suite:** `56 passed, 0 failed` (`46.04s`)
- **Phase 16 regression & 4-role API E2E module:** `6 passed, 0 failed` (`6.29s`) — **effective total: 62/62 passing** (`10` real bugs fixed during Phase 16; see [docs/known-issues.md](./docs/known-issues.md))
- **Frontend production build (`npm run build`):** `1741` modules transformed in `4.01s` — **0 errors, 0 warnings**
- **Production WSGI startup:** Passed (`DEBUG=False`, `83` routes)
- **Secret / TODO / Log scan:** `0` matches
- **Not executed in Phase 16:** Headless browser Playwright E2E (`playwright` not installed in `backend/.venv`), live AWS EC2/DynamoDB/SNS calls, live Razorpay transactions, Linux Gunicorn runtime.

*(Add captured UI screenshots under `docs/screenshots/` before final PDF export.)*

---

## 15. Limitations (Implemented vs. Pending)

- **Implemented & Verified Locally:** All 4 role portals, 8-table DynamoDB persistence, transactional outbox SNS logic (mocked), Razorpay HMAC verification & settlement math, governance audit logs, BI analytics & CSV export.
- **Pending External Configuration / Approval:** Live AWS EC2/DynamoDB/SNS provisioning, TLS certificate attachment, and live Razorpay merchant credentials (COD works standalone).
- **Not Implemented:** Live GPS courier tracking, automated Razorpay Refund API calls (cancelled paid orders are flagged `REFUND_PENDING`), WebSockets/SSE push (uses 15s polling), aggregated public featured-menu API (current N+1 fetches on landing/search), and distributed JTI revocation store (currently in-memory).

---

## 16. Conclusion

CraveCloud fulfills its design goals as a modular, security-focused, cloud-ready Online Food Delivery Platform. Automated verification confirms **62/62 effective passing backend tests**, a **0-warning React production build**, least-privilege IAM alignment, pre-assignment PII protection, and decoupled non-fatal SNS notification handling. It is ready for academic submission, local demonstration, and portfolio handover, with a clear, audited checklist for live AWS launch once approved.

---

## 17. Future Scope

1. Provision live AWS EC2/DynamoDB/SNS stack and enable HTTPS via Certbot.
2. Connect live Razorpay merchant keys and implement automated Refund API execution.
3. Add WebSockets/SSE and map-based live courier GPS tracking.
4. Introduce a single public featured-menu endpoint to remove catalog N+1 calls.
5. Move JWT JTI revocation storage to DynamoDB TTL or Redis and schedule `retry_outbox_events`.
6. Configure GitHub Actions CI/CD with OIDC IAM roles.

---

## 18. References

- `[Insert College / Faculty Approved Literature References Here]`
- Flask Official Documentation: `https://flask.palletsprojects.com/`
- React Documentation: `https://react.dev/`
- Amazon DynamoDB Developer Guide: `https://docs.aws.amazon.com/amazondynamodb/`
- Amazon SNS Developer Guide: `https://docs.aws.amazon.com/sns/`
- AWS IAM Best Practices: `https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html`
- Razorpay API Documentation: `https://razorpay.com/docs/api/`
