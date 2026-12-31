# CraveCloud — Online Food Delivery Platform

A cloud-ready, four-role online food delivery platform connecting **Customers**, **Restaurants**, **Delivery Partners**, and **Platform Administrators**, built with **Flask**, **React (Vite)**, **Tailwind CSS**, **Amazon DynamoDB**, **Amazon SNS**, and **AWS EC2 / IAM** deployment artifacts.

> **Release Status:** Verified locally (`62/62` automated backend tests passing in isolation, `0`-error/`0`-warning Vite production build, production WSGI validated). **Not yet deployed to live AWS** — EC2/DynamoDB/SNS provisioning and Razorpay merchant credentials require explicit configuration and approval. See [docs/deployment-checklist.md](./docs/deployment-checklist.md).

---

## 1. Problem Statement

Conventional food delivery prototypes often lack strict server-side pricing validation, concurrency-safe delivery claiming, least-privilege cloud security, pre-assignment customer privacy protection, and decoupled event notifications. **CraveCloud** addresses these gaps with a modular REST API, indexed Amazon DynamoDB queries, conditional transactions (`TransactWriteItems`), transactional outbox Amazon SNS publishing, HttpOnly JWT + CSRF RBAC, and operational BI analytics with formula-safe CSV exports.

## 2. Objectives

1. Support end-to-end workflows across four distinct roles: `CUSTOMER`, `RESTAURANT`, `DELIVERY_PARTNER`, and `ADMIN`.
2. Model access patterns across 8 Amazon DynamoDB tables and 13 GSIs without routine full-table scans.
3. Enforce idempotency (`Idempotency-Key`), single-restaurant carts, server-computed totals, and atomic double-claim protection (`409 Conflict`).
4. Decouple Amazon SNS notifications via a DynamoDB transactional outbox with bounded retries and non-PII payloads.
5. Prepare production deployment configs (Ubuntu EC2, Nginx, Gunicorn, systemd, least-privilege IAM instance profiles) without committing credentials.

## 3. Implemented Features

- **Authentication & RBAC:** Role-specific registration (`customer`, `restaurant`, `delivery`), login, refresh, logout, JTI revocation, HttpOnly cookies + CSRF protection, and operator-only admin CLI provisioning (`scripts/create_admin.py`).
- **Customer Experience:** Public catalog & browsing, debounced restaurant search/cuisine/open-now filters, food search, persistent single-restaurant cart, server-validated checkout preview, COD ordering (plus Razorpay UPI/Card integration requiring merchant keys), order confirmation, status tracking (15s polling), and profile management.
- **Restaurant Management:** Single-restaurant-per-owner guard, open/closed toggle, menu CRUD with `AVAILABLE` / `UNAVAILABLE` / `OUT_OF_STOCK` statuses, live order queue (`PENDING → ACCEPTED → PREPARING → READY_FOR_PICKUP` or `REJECTED`), and dashboard stats.
- **Delivery Partner Portal:** Unassigned ready-order feed with pre-assignment customer PII masking, atomic claim transaction (`409` on concurrent double-claim), sequential lifecycle (`ASSIGNED → PICKED_UP → IN_TRANSIT / OUT_OF_DELIVERY → DELIVERED`), status history, and completed delivery history.
- **Admin Governance & BI Analytics:** Platform overview, user/restaurant/partner suspension with historical order preservation, self-lockout protection, immutable audit logs (`FoodDelivery_AuditLogs`), UTC date-bounded analytics (`today`, `7d`, `30d`, `90d`, `custom`), `day`/`week`/`month` trend grouping, and formula-injection-safe CSV export.
- **Notifications (AWS SNS + In-App):** DynamoDB transactional outbox (`OUTBOX#<event_id>`), duplicate suppression, bounded retries, user mute preferences, and `NotificationBell` across all authenticated layouts.
- **Payment Integration (Razorpay):** Public config endpoint, UPI collect initiation, card checkout initiation, HMAC-SHA256 signature verification, webhook handler, and marketplace escrow settlement split calculation. Returns `503` cleanly when merchant keys are absent (never fakes online payments).

See [docs/feature-checklist.md](./docs/feature-checklist.md) for the complete module-by-module mapping.

## 4. User Roles

| Role | Primary Portal | Key Capabilities |
| --- | --- | --- |
| `CUSTOMER` | `/customer/*` | Browse kitchens & menus, manage cart, preview/place orders, cancel pending orders, track status, manage profile |
| `RESTAURANT` | `/restaurant/*` | Manage kitchen profile & open/closed status, CRUD menu items & availability, process incoming orders |
| `DELIVERY_PARTNER` | `/delivery/*` | View ready pickups (PII masked pre-accept), claim deliveries atomically, update pickup/transit/delivery status, view history |
| `ADMIN` | `/admin/*` | Govern users/kitchens/partners, monitor orders, inspect immutable audit logs, view BI analytics & export CSVs |

## 5. Technology Stack

- **Frontend:** React 19, Vite 7, Tailwind CSS 3, React Router 7, Axios, Lucide React
- **Backend:** Python 3.13 (3.10+), Flask 3.1 (Application Factory + 15 Blueprints / 83 routes), Flask-JWT-Extended 4.7, Flask-CORS 5.0, Flask-Limiter 3.10, Marshmallow 3.26, Werkzeug Security, Boto3 1.37, Gunicorn 23.0 (Linux/EC2)
- **Testing & Local Emulation:** Pytest 8.3, Moto 5.1 (in-memory DynamoDB & SNS)
- **Cloud & Deployment (Prepared Artifacts):** Amazon DynamoDB (8 tables, 13 GSIs), Amazon SNS, AWS IAM (least-privilege EC2 Instance Profile), Amazon EC2 (Ubuntu 24.04 LTS), Nginx, systemd

## 6. Architecture Overview

```text
Browser (React 19 + Vite + Tailwind CSS)
   │  HTTP/HTTPS REST JSON (HttpOnly JWT Cookie + CSRF Header)
   ▼
Nginx Reverse Proxy (EC2 Ubuntu, / -> dist/, /api/ -> 127.0.0.1:5000)
   │  ProxyFix
   ▼
Gunicorn + Flask App Factory (15 Blueprints, 83 Routes: Routes -> Services -> Repositories)
   ├──▶ Amazon DynamoDB (8 Tables, 13 GSIs, Boto3 via IAM Instance Profile)
   ├──▶ Amazon SNS (Transactional Outbox, Non-PII Event Payloads)
   └──▶ Razorpay REST API (Optional — UPI/Card when keys are configured; COD works standalone)
```

For full Mermaid diagrams (system, customer, restaurant, delivery, admin/analytics, and AWS deployment), see [docs/architecture-diagrams.md](./docs/architecture-diagrams.md).

## 7. Project Folder Structure

```text
AWS Project/
├── backend/
│   ├── app/
│   │   ├── aws/              # dynamodb.py, schema.py, seed.py, sns_client.py
│   │   ├── middleware/       # auth_middleware.py, error_handler.py
│   │   ├── models/           # Domain models
│   │   ├── repositories/     # 8 DynamoDB repositories
│   │   ├── routes/           # 15 Flask blueprints
│   │   ├── services/         # Business logic (incl. payment, analytics, outbox)
│   │   ├── utils/            # constants, exceptions, responses, validators
│   │   ├── __init__.py       # Flask app factory
│   │   ├── config.py         # Dev / Testing / Production configs + validation
│   │   └── extensions.py     # CORS, JWT, Rate limiter
│   ├── scripts/              # create_tables.py, seed_data.py, create_admin.py, delete_tables.py
│   ├── tests/                # 14 pytest modules (62 tests)
│   ├── .env.example
│   ├── .env.production.example
│   ├── requirements.txt
│   ├── run.py
│   └── wsgi.py               # Gunicorn production entrypoint
├── frontend/
│   ├── src/
│   │   ├── components/       # Reusable UI (Navbar, Sidebar, OrderTracker, NotificationBell, etc.)
│   │   ├── context/          # AuthContext, CartContext, ToastContext
│   │   ├── hooks/            # useAuth, useCart, useToast
│   │   ├── layouts/          # PublicLayout, DashboardLayout
│   │   ├── pages/            # public, auth, customer, restaurant, delivery, admin
│   │   ├── routes/           # AppRoutes, ProtectedRoute
│   │   ├── services/         # Axios client + domain services
│   │   └── utils/            # constants, formatters
│   ├── .env.example
│   ├── .env.production.example
│   ├── package.json
│   └── vite.config.js        # Dev proxy /api -> http://127.0.0.1:5000
├── deploy/                   # deploy.sh, health_check.sh, gunicorn.conf.py, nginx, systemd, SG rules
├── infra/iam/                # EC2 trust + scoped DynamoDB/SNS least-privilege policies
├── docs/                     # QA reports, architecture diagrams, demo guide, checklists
├── dev.mjs                   # Single-command local launcher (backend + Moto + frontend)
├── dev_backend.py            # Local Moto DynamoDB + table init + seed + Flask API
├── package.json              # Root runner scripts (npm run dev, build, test)
└── README.md
```

## 8. Prerequisites

- **Python 3.10+** (tested on Python 3.13.3)
- **Node.js 18+ / 20+** and `npm`
- **Optional (persistent local DB):** DynamoDB Local (Java) on `http://localhost:8000`
- **Optional (live cloud):** AWS account with IAM, DynamoDB, SNS, EC2 permissions & budget alert configured

## 9. Quick Start (Single Command — In-Memory Moto DynamoDB)

From the project root in PowerShell:

```powershell
cd "C:\Users\adnan\OneDrive\Desktop\AWS Project"
npm run dev
```

This runs [dev.mjs](./dev.mjs) + [dev_backend.py](./dev_backend.py), which:
1. Starts an in-memory **Moto DynamoDB** server (first free port in `8000`, `8001`, `8002`, `8005`)
2. Creates all 8 DynamoDB tables and seeds demo accounts/restaurants/menu/order
3. Provisions a local Admin account (configurable via `DEV_ADMIN_EMAIL` / `DEV_ADMIN_PASSWORD`)
4. Starts **Flask API** at `http://127.0.0.1:5000` (readiness: `/api/health/ready`)
5. Starts **React (Vite)** at `http://localhost:5173` (proxying `/api` to port `5000`)

> **Note:** In-memory Moto data resets every time `npm run dev` restarts. For demo account setup and walkthrough steps without exposing passwords, see [docs/demo-guide.md](./docs/demo-guide.md).

## 10. Backend Installation & Startup (Manual / Persistent DB)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Provision tables & optional sample data (requires DynamoDB Local or AWS credentials)
python -m scripts.create_tables
python -m scripts.seed_data
python run.py
```

Verify health & readiness:
```powershell
Invoke-RestMethod -Uri http://127.0.0.1:5000/api/health
Invoke-RestMethod -Uri http://127.0.0.1:5000/api/health/ready
```

## 11. Frontend Installation & Startup (Manual)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`. Build production bundle:
```powershell
cd frontend
npm run build
```

## 12. Environment Variable Setup

- **Backend local template:** [backend/.env.example](./backend/.env.example)
- **Backend production template:** [backend/.env.production.example](./backend/.env.production.example)
- **Frontend local template:** [frontend/.env.example](./frontend/.env.example)
- **Frontend production template:** [frontend/.env.production.example](./frontend/.env.production.example)

Key variables (placeholders only — never commit populated `.env` files):
- `APP_ENV`, `FLASK_ENV`, `PORT`, `LOG_LEVEL`, `STRICT_PRODUCTION_VALIDATION`
- `SECRET_KEY`, `JWT_SECRET_KEY`, `JWT_COOKIE_SECURE`, `JWT_COOKIE_SAMESITE`, `CORS_ORIGINS`
- `DEFAULT_DELIVERY_FEE` (`35.0`), `DEFAULT_TAX_RATE` (`0.0`)
- `AWS_REGION`, `DYNAMODB_ENDPOINT_URL` (empty on EC2), and the 8 `*_TABLE` names
- `SNS_ENABLED` (`false` locally), `SNS_TOPIC_ARN`, `SNS_ORDER_TOPIC_ARN`, `SNS_DELIVERY_TOPIC_ARN`, `SNS_MAX_RETRIES`
- `PAYMENT_GATEWAY`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, `PLATFORM_MERCHANT_NAME`, `PLATFORM_COMMISSION_RATE`

## 13. DynamoDB Configuration

All 8 tables use `PAY_PER_REQUEST` billing (defined in [backend/app/aws/schema.py](./backend/app/aws/schema.py)):
- `FoodDelivery_Users`, `FoodDelivery_Restaurants`, `FoodDelivery_Menus`, `FoodDelivery_Orders`, `FoodDelivery_Deliveries`, `FoodDelivery_Carts`, `FoodDelivery_Notifications`, `FoodDelivery_AuditLogs` (13 GSIs total).
- Provision idempotently via `python -m scripts.create_tables` using operator credentials (runtime EC2 IAM policy intentionally omits `CreateTable` and `ListTables`).
- See [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md) and [AWS_SETUP.md](./AWS_SETUP.md).

## 14. SNS Integration Overview

- Domain events (`ORDER_PLACED`, `ORDER_ACCEPTED`, `ORDER_REJECTED`, `ORDER_CANCELLED`, `ORDER_READY`, `DELIVERY_ASSIGNED`, `ORDER_PICKED_UP`, `ORDER_IN_TRANSIT`, `ORDER_DELIVERED`) are written atomically to `FoodDelivery_Notifications` with an `OUTBOX#<event_id>` deduplication record before publishing to Amazon SNS.
- SNS failures are caught, logged, and recorded as `FAILED` in the outbox without rolling back or falsely failing the customer's order.
- SNS payloads contain metadata only (IDs, event type, status, timestamp) — **zero customer PII**.
- `SNS_ENABLED=false` is the safe local default.

## 15. EC2 Deployment Instructions

> **Status:** Artifacts audited and ready; **live EC2 has not been provisioned yet**.

Follow [docs/deployment-checklist.md](./docs/deployment-checklist.md) and [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md):
1. Configure AWS Budgets alert and replace placeholders in `infra/iam/*.json` and `deploy/security-group-rules.json`.
2. Create IAM Role/Instance Profile (`cravecloud-ec2-role`) and 8 DynamoDB tables using operator credentials.
3. Launch Ubuntu 24.04 LTS EC2 (`t3.micro`, 20 GB `gp3`, IMDSv2 required), install Python 3 / Nginx / Node 20, clone repo to `/opt/cravecloud`.
4. Populate `/opt/cravecloud/backend/.env` (`chmod 600`, leave AWS key vars unset).
5. Run `sudo bash deploy/deploy.sh` (see known note about Step 3 table creation in [docs/known-issues.md](./docs/known-issues.md)).
6. Verify with `bash /opt/cravecloud/deploy/health_check.sh` and attach TLS via Certbot.

## 16. Testing Commands

```powershell
# All backend automated tests (Moto-mocked DynamoDB & SNS)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Phase 16 regression & 4-role API E2E module only
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_phase16_regressions.py -v

# Frontend production bundle check
cd frontend
npm run build
```

Root shortcuts from [package.json](./package.json): `npm run dev`, `npm run dev:backend`, `npm run dev:frontend`, `npm run build`, `npm run test`.  
Latest executed verification results are recorded in [docs/test-report.md](./docs/test-report.md) (**62/62 effective passing**, Vite build **0 errors / 0 warnings**).

## 17. API Documentation Reference

- Complete implemented REST API reference (15 blueprints, 83 routes): [API_DOCUMENTATION.md](./API_DOCUMENTATION.md)
- Admin analytics formulas & CSV rules: [ANALYTICS_GUIDE.md](./ANALYTICS_GUIDE.md)
- Admin CLI provisioning & governance: [ADMIN_GUIDE.md](./ADMIN_GUIDE.md)
- End-user walkthrough: [USER_GUIDE.md](./USER_GUIDE.md)

## 18. Known Limitations

- Live AWS EC2, DynamoDB, and SNS resources are **not yet provisioned** (pending explicit budget/account approval).
- Online UPI/Card payments (Razorpay) require merchant credentials; unconfigured environments safely return `503`, while COD works out of the box.
- Order cancellation on already-`PAID` orders sets `payment_status = "REFUND_PENDING"` (automated Razorpay Refund API call is not implemented).
- Order tracking and notifications use 15s API polling (no live GPS or WebSockets).
- `LandingPage.jsx` and `FoodSearch.jsx` issue per-restaurant menu requests (N+1) without a batch public catalog endpoint.
- Headless browser Playwright E2E could not be re-run in Phase 16 because `playwright` is not installed in `backend/.venv`.

Full list: [docs/known-issues.md](./docs/known-issues.md).

## 19. Future Enhancements

- Automated Razorpay Refunds API integration and settlement payout automation.
- Real-time WebSockets/SSE push and live GPS courier tracking map.
- Aggregated public featured-menu endpoint to eliminate N+1 catalog calls.
- Distributed JTI token revocation store (DynamoDB TTL / Redis) for multi-worker HA.
- Scheduled background worker for `NotificationService.retry_outbox_events`.
- Automated CI/CD pipeline (GitHub Actions with OIDC IAM roles).

## 20. Screenshots

*Placeholders — add captured PNGs under `docs/screenshots/` before publishing publicly:*

| View | Placeholder |
| --- | --- |
| Landing Page & Restaurant Catalog | `[Add screenshot: docs/screenshots/landing.png]` |
| Customer Menu, Cart & Checkout | `[Add screenshot: docs/screenshots/customer-checkout.png]` |
| Customer Order Tracking | `[Add screenshot: docs/screenshots/order-tracking.png]` |
| Restaurant Menu & Order Queue | `[Add screenshot: docs/screenshots/restaurant-orders.png]` |
| Delivery Partner Assignments & Trip | `[Add screenshot: docs/screenshots/delivery-panel.png]` |
| Admin Dashboard, Audit Logs & Analytics BI | `[Add screenshot: docs/screenshots/admin-analytics.png]` |

---

## Documentation Index

| Document | Purpose |
| --- | --- |
| [docs/feature-checklist.md](./docs/feature-checklist.md) | Complete module-to-route-to-table feature inventory |
| [docs/test-report.md](./docs/test-report.md) | Phase 16 executed tests, E2E results, and unexecuted checks |
| [docs/deployment-checklist.md](./docs/deployment-checklist.md) | AWS readiness checklist, rollback plan, and cost considerations |
| [docs/known-issues.md](./docs/known-issues.md) | Blockers, limitations, and 10 bugs fixed in Phase 16 |
| [docs/architecture-diagrams.md](./docs/architecture-diagrams.md) | Mermaid system, workflow, and AWS deployment diagrams |
| [docs/demo-guide.md](./docs/demo-guide.md) | 5–10 minute demo script, troubleshooting & viva explanation |
| [PROJECT_REPORT.md](./PROJECT_REPORT.md) | Structured MCA academic project report |
| [API_DOCUMENTATION.md](./API_DOCUMENTATION.md) | Actual implemented REST API documentation (15 blueprints) |
| [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md) | 8 DynamoDB tables, PK/SK, and 13 GSIs |
| [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md) | EC2 Ubuntu + Nginx + Gunicorn + systemd guide |
| [IAM_POLICIES.md](./IAM_POLICIES.md) | Least-privilege IAM policy documentation |
| [PRESENTATION_OUTLINE.md](./PRESENTATION_OUTLINE.md) | Viva & presentation slide outline |
| [DEVELOPMENT_PROGRESS.md](./DEVELOPMENT_PROGRESS.md) | Phase 1–17 completion ledger |
