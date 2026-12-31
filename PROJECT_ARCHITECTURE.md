# PROJECT ARCHITECTURE — Next-Gen Online Food Delivery Platform

**Project Title:** Next-Gen Online Food Delivery Platform Powered by Flask and AWS EC2, DynamoDB, IAM, and SNS  
**Version:** 1.0.0 (Phase 1 Architecture Blueprint)  
**Status:** Phase 1 Complete — Awaiting Confirmation for Phase 2  

---

## 1. Overall System Architecture

The platform is a cloud-native, three-sided online food delivery marketplace connecting **Customers**, **Restaurants**, and **Delivery Partners**. It follows a decoupled client-server architecture deployed on **AWS EC2 (Ubuntu)** behind **Nginx** and **Gunicorn**, backed by **Amazon DynamoDB** for low-latency NoSQL persistence and **Amazon SNS** for event-driven notifications.

### High-Level Architecture Diagram

```mermaid
flowchart TB
    subgraph Clients["Client Layer (Browser / Mobile Web)"]
        CUST["Customer Web App<br/>(React + Vite + Tailwind)"]
        REST["Restaurant Dashboard<br/>(React + Vite + Tailwind)"]
        DELIV["Delivery Partner Dashboard<br/>(React + Vite + Tailwind)"]
    end

    subgraph EC2["AWS EC2 Instance (Ubuntu + IAM Instance Profile)"]
        NGINX["Nginx Reverse Proxy<br/>(Port 80 / 443 HTTPS)"]
        STATIC["Static SPA Bundle<br/>(frontend/dist)"]
        GUNICORN["Gunicorn WSGI Server<br/>(127.0.0.1:5000)"]
        FLASK["Flask Application Factory<br/>(Blueprints + Services + JWT)"]
    end

    subgraph AWS["AWS Managed Services (Boto3 via Instance Profile)"]
        IAM["AWS IAM Role<br/>(Least-Privilege EC2 Profile)"]
        DDB[("Amazon DynamoDB<br/>Users, Restaurants, Menus,<br/>Orders, Delivery, Notifications")]
        SNS["Amazon SNS<br/>(Order & Delivery Topics)"]
    end

    subgraph Subscribers["Notification Targets"]
        EMAIL["Email / SMS / Webhook<br/>(SNS Subscriptions)"]
    end

    CUST & REST & DELIV -->|HTTPS / REST JSON| NGINX
    NGINX -->|/| STATIC
    NGINX -->|/api/*| GUNICORN
    GUNICORN --> FLASK
    IAM -.->|Temporary STS Credentials| FLASK
    FLASK -->|Read / Write / Query| DDB
    FLASK -->|Publish Order Events| SNS
    SNS --> EMAIL
```

### Architectural Principles

1. **Decoupled Frontend & Backend:** React SPA communicates exclusively with Flask REST APIs (`/api/v1/...`) over JSON with JWT bearer authentication.
2. **Layered Backend Separation:** Routes handle HTTP parsing and response serialization; Services enforce business rules, ownership checks, and state transitions; Models/Repositories abstract DynamoDB operations; AWS clients are isolated in `app/aws/`.
3. **Zero-Scan Data Access:** DynamoDB partition keys, sort keys, and Global Secondary Indexes (GSIs) are designed around every application access pattern so standard queries avoid full-table `Scan` operations.
4. **Zero-Secret AWS Access in Production:** Production EC2 uses an **IAM Instance Profile** (no hardcoded `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY`). Local development supports **DynamoDB Local** (or AWS CLI/dev profile) and mocked/local SNS fallback.
5. **Free-Tier & Cost-Aware Design:** Single Ubuntu EC2 instance hosts Nginx, built React static assets, and Gunicorn/Flask; DynamoDB uses On-Demand or low-provisioned Free-Tier capacity; SNS uses lightweight topic publishing without unnecessary managed queues or paid load balancers unless scaled later.

---

## 2. Complete Application Workflow & Order State Machine

### 2.1 End-to-End 20-Step Workflow

1. **Customer Authentication:** Customer registers or logs in; receives JWT access/refresh tokens.
2. **Browse Restaurants:** Customer views open restaurants (queried via DynamoDB GSI, paginated).
3. **Select Restaurant:** Customer opens a restaurant detail page and views metadata + open/closed status.
4. **Browse Menu:** Customer views food items, prices, availability, and filters by category or search term.
5. **Manage Cart:** Customer adds items (single-restaurant cart enforcement to avoid split-order ambiguity), updates quantities, or removes items.
6. **Checkout & Place Order:** Customer selects/confirms delivery address and payment method (`COD` or `DEMO_ONLINE`), then submits the order.
7. **Server-Side Validation:** Flask validates JWT role (`customer`), verifies restaurant is open, checks item availability, recalculates totals strictly from authoritative DynamoDB menu prices (never trusting client totals), and validates delivery address.
8. **Persist Order:** Order is stored in DynamoDB `Orders` table with initial status `PLACED`.
9. **Order Confirmation Notification:** Flask invokes `SNSService` to publish an `ORDER_PLACED` event (sanitized payload, no PII) and writes an in-app notification record.
10. **Restaurant Receives Order:** Restaurant dashboard polls/refreshes incoming orders (`PLACED`) via `/api/v1/restaurants/me/orders`.
11. **Restaurant Decision:** Restaurant accepts (`ACCEPTED`) or rejects (`REJECTED`) the order. Rejected orders notify the customer and close the workflow.
12. **Preparation Starts:** Restaurant transitions accepted order to `PREPARING`.
13. **Ready for Pickup:** Restaurant marks order `READY_FOR_PICKUP`. System creates/opens a `Delivery` assignment record or makes the order eligible for delivery partner assignment/claim.
14. **Delivery Partner Assignment:** Available delivery partner sees assigned/available pickup tasks in their dashboard.
15. **Partner Accepts Assignment:** Delivery partner accepts the delivery (`Delivery.delivery_status = ACCEPTED`), binding `delivery_partner_id` to both `Delivery` and `Orders`.
16. **Order Picked Up:** Delivery partner picks up food from the restaurant (`PICKED_UP`, `picked_up_at` timestamp recorded).
17. **Delivery In Progress:** Delivery partner updates status to `OUT_FOR_DELIVERY` while en route.
18. **Live Status Visibility:** Customer dashboard polls `/api/v1/orders/<order_id>/tracking` to see real-time order progress, assigned partner name/phone, and status timestamps.
19. **Order Delivered:** Delivery partner marks the order `DELIVERED` (`delivered_at` recorded; COD payment marked `PAID`).
20. **Completed History:** Order and delivery records remain queryable in Customer Order History, Restaurant Completed Orders, and Delivery Partner History.

### 2.2 Order Status State Machine & Controlled Transitions

All status changes are validated server-side against an explicit transition matrix and role/ownership rules:

```mermaid
stateDiagram-v2
    [*] --> PLACED : Customer places order
    PLACED --> ACCEPTED : Restaurant accepts
    PLACED --> REJECTED : Restaurant rejects
    PLACED --> CANCELLED : Customer cancels (before acceptance)

    ACCEPTED --> PREPARING : Restaurant starts prep
    ACCEPTED --> CANCELLED : Restaurant cancels (edge case)

    PREPARING --> READY_FOR_PICKUP : Restaurant marks ready
    READY_FOR_PICKUP --> ASSIGNED : Delivery partner assigned / accepts
    ASSIGNED --> PICKED_UP : Delivery partner picks up
    PICKED_UP --> OUT_FOR_DELIVERY : Delivery partner en route
    OUT_FOR_DELIVERY --> DELIVERED : Delivery partner marks delivered

    REJECTED --> [*]
    CANCELLED --> [*]
    DELIVERED --> [*]
```

| Current Status | Allowed Next Statuses | Authorized Actor | Notes |
|---|---|---|---|
| `PLACED` | `ACCEPTED`, `REJECTED`, `CANCELLED` | Restaurant Owner (`ACCEPTED`/`REJECTED`); Customer (`CANCELLED`) | Customer cancellation only permitted while `PLACED` |
| `ACCEPTED` | `PREPARING`, `CANCELLED` | Restaurant Owner | Customer cannot self-cancel once accepted |
| `PREPARING` | `READY_FOR_PICKUP` | Restaurant Owner | Creates/opens delivery task |
| `READY_FOR_PICKUP` | `ASSIGNED` | Delivery Partner (claim/accept) or System Assignment | Binds `delivery_partner_id` atomically |
| `ASSIGNED` | `PICKED_UP` | Assigned Delivery Partner | Records `picked_up_at` |
| `PICKED_UP` | `OUT_FOR_DELIVERY`, `DELIVERED` | Assigned Delivery Partner | Supports direct delivery or explicit en-route step |
| `OUT_FOR_DELIVERY` | `DELIVERED` | Assigned Delivery Partner | Records `delivered_at`; settles `COD` payment |
| `REJECTED`, `CANCELLED`, `DELIVERED` | *(Terminal)* | None | Immutable completed/closed states |

---

## 3. User-Role Workflows

### A. Customer (`role = "customer"`)
- **Onboarding & Profile:** Register with name, email, phone, password, and default delivery address; login via JWT; view/edit profile and delivery address.
- **Discovery:** Browse open restaurants, search by restaurant name or food item, filter food by category (`Biryani`, `Pizza`, `Burgers`, `Desserts`, `Beverages`, etc.), view restaurant details and full menu.
- **Cart & Ordering:** Add/update/remove items in client-persisted cart (validated against active restaurant), choose delivery address & payment method (`COD` / `DEMO_CARD` / `DEMO_UPI`), place order.
- **Tracking & History:** View active orders with step-by-step live status tracker (polling), cancel `PLACED` orders with confirmation dialog, view past orders, and check in-app notification feed.

### B. Restaurant (`role = "restaurant"`)
- **Onboarding & Profile:** Register as a restaurant owner, create/manage restaurant profile (name, description, address, cuisine, image URL, open/closed toggle).
- **Dashboard Analytics:** View key operational stats (total orders, pending orders, active prep orders, completed orders, total revenue from delivered orders).
- **Menu Management (CRUD):** Add new food items, edit details/prices/images, toggle item availability (`available` / `unavailable`), delete food items.
- **Order Fulfillment:** View incoming `PLACED` orders, accept or reject orders, advance status (`PREPARING` → `READY_FOR_PICKUP`), view completed/rejected order history.

### C. Delivery Partner (`role = "delivery_partner"`)
- **Onboarding & Profile:** Register and log in as a delivery partner; view/update profile and phone/availability details.
- **Assignment Queue:** View available `READY_FOR_PICKUP` orders (or directly assigned deliveries) showing restaurant pickup address, customer delivery address, and order items summary.
- **Active Delivery Execution:** Accept delivery assignment (preventing double-claiming via DynamoDB conditional write), mark food as `PICKED_UP`, update status to `OUT_FOR_DELIVERY`, and mark `DELIVERED`.
- **History:** View completed deliveries and delivery timestamps.

---

## 4. Backend Architecture (Flask)

### 4.1 Design Pattern: Application Factory + Blueprints + Service Layer

- **Application Factory (`app/__init__.py`):** `create_app(config_name)` initializes configuration, extensions (`JWTManager`, `CORS`), structured logging, global error handlers, health check endpoint, and registers all API blueprints under `/api/v1`.
- **Configuration (`app/config.py`):** Environment-driven classes (`DevelopmentConfig`, `TestingConfig`, `ProductionConfig`) loaded via `python-dotenv`. Validates required production settings without exposing secrets.
- **Middleware & Security (`app/middleware/`):**
  - JWT authentication verification via `Flask-JWT-Extended`.
  - Custom `@role_required(*roles)` decorator enforcing strict RBAC (`customer`, `restaurant`, `delivery_partner`).
  - Resource-ownership guards inside services (e.g., verifying `restaurant.owner_id == current_user_id`, `order.customer_id == current_user_id`, `delivery.delivery_partner_id == current_user_id`).
  - Standardized JSON error responses (`400`, `401`, `403`, `404`, `409`, `422`, `500`).
- **Blueprints (`app/routes/`):**
  - `auth_routes.py` (`/api/v1/auth`)
  - `customer_routes.py` (`/api/v1/customers`)
  - `restaurant_routes.py` (`/api/v1/restaurants`)
  - `menu_routes.py` (`/api/v1/menus`)
  - `order_routes.py` (`/api/v1/orders`)
  - `delivery_routes.py` (`/api/v1/deliveries`)
  - `notification_routes.py` (`/api/v1/notifications`)
- **Service Layer (`app/services/`):** Encapsulates validation, price calculation, state-machine transitions, ownership authorization, and coordinates DynamoDB models + SNS notifications.
- **Data Access / Models (`app/models/`):** Encapsulates Boto3 DynamoDB table interactions, key construction, pagination (`Limit` + `ExclusiveStartKey` base64 cursor), and `Decimal`/JSON conversion.
- **AWS Integration (`app/aws/`):**
  - `dynamodb.py`: Shared Boto3 resource/client factory supporting both `DYNAMODB_ENDPOINT_URL` (DynamoDB Local) and production AWS DynamoDB (via EC2 IAM Role).
  - `sns.py`: Reusable `SNSService` publishing sanitized event messages to configurable topic ARNs with error handling and logging.
  - `init_db.py`: Standalone idempotent script to provision all DynamoDB tables and GSIs locally or in AWS.

---

## 5. Frontend Architecture (React + Vite + Tailwind CSS)

### 5.1 Design Philosophy & Visual System

Inspired by **Swiggy**, **Zomato**, and **Uber Eats**:
- **Color Palette:** Warm appetizing accent (`#FF5200` Sunset Orange / `#E23744` Crisp Coral) paired with clean off-white surfaces (`#F8FAFC`), crisp white cards (`#FFFFFF`), deep slate typography (`#0F172A`), muted metadata (`#64748B`), and semantic status badges (Emerald for Delivered, Amber for Preparing, Sky Blue for Out for Delivery, Rose for Rejected/Cancelled).
- **Typography:** `Plus Jakarta Sans` / `Inter` for clean UI hierarchy and tabular numerals for prices and order totals.
- **UX Standards:** Sticky glassmorphic navbar, role-specific collapsible sidebar layouts for Restaurant & Delivery dashboards, food cards with aspect-ratio-locked imagery and quick-add controls, skeleton loaders, toast notifications, empty/error states, and confirmation modals for destructive/irreversible actions (delete menu item, cancel order, reject order).

### 5.2 State Management & Routing

- **Contexts (`src/context/`):**
  - `AuthContext.jsx`: Stores JWT token, decoded user profile & role, login/logout/register actions, and session persistence.
  - `CartContext.jsx`: Manages customer cart items, single-restaurant guard, quantity updates, subtotal calculation, and `localStorage` persistence.
  - `ToastContext.jsx`: Global toast notification queue (success, error, info, warning).
- **API Client (`src/services/api.js`):** Centralized Axios instance with base URL from `VITE_API_BASE_URL`, automatic `Authorization: Bearer <token>` request interceptor, and `401` response interceptor handling expired tokens cleanly.
- **Protected Routes (`src/routes/`):** `ProtectedRoute` checks authentication and allowed `role` (`customer`, `restaurant`, `delivery_partner`) and redirects unauthorized users to their respective dashboard or `/login`.
- **Live Order Tracking (`src/hooks/useOrderPolling.js`):** Polls `/api/v1/orders/<order_id>/tracking` every 5–8 seconds while an order is in an active non-terminal status, automatically stopping once `DELIVERED`, `CANCELLED`, or `REJECTED` (and pausing when tab is hidden). Architecture separates the tracking UI component from the data hook so WebSockets or GPS map providers can be plugged in later without rewriting UI components.

---

## 6. DynamoDB Table Design Summary

*(Full attribute specifications, GSI keys, and query expressions are documented in [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md).)*

| Table Name | Partition Key (PK) | Sort Key (SK) | Global Secondary Indexes (GSIs) | Primary Purpose |
|---|---|---|---|---|
| `Users` | `user_id` | — | `email-index` (`email`), `role-index` (`role`, `created_at`) | Customer, Restaurant Owner, and Delivery Partner accounts |
| `Restaurants` | `restaurant_id` | — | `owner-index` (`owner_id`), `status-index` (`is_open_flag`, `created_at`), `cuisine-index` (`cuisine`, `created_at`) | Restaurant storefronts, open status, and discovery |
| `Menus` | `restaurant_id` | `menu_id` | `menu-id-index` (`menu_id`), `category-index` (`category`, `food_name`) | Restaurant food items, pricing, categories, availability |
| `Orders` | `order_id` | — | `customer-orders-index`, `restaurant-orders-index`, `status-orders-index`, `delivery-partner-orders-index` | Order lifecycle, items snapshot, payment, and tracking |
| `Delivery` | `delivery_id` | — | `order-delivery-index`, `partner-deliveries-index`, `delivery-status-index` | Delivery partner assignment, pickup & delivery timestamps |
| `Notifications` | `notification_id` | — | `user-notifications-index` (`user_id`, `created_at`) | In-app notification feed paired with SNS external notifications |

---

## 7. AWS Service Integration Architecture

| AWS Service | Role in Platform | Security & Configuration |
|---|---|---|
| **Amazon EC2** | Hosts Ubuntu 22.04/24.04 LTS server running Nginx (reverse proxy + SPA static files), Gunicorn, and Flask API as a `systemd` service | Security Group allows ports `22` (SSH restricted to admin IP), `80` (HTTP), `443` (HTTPS); port `5000` bound to `127.0.0.1` only |
| **AWS IAM** | Provides temporary credentials via an **EC2 Instance Profile** attached to the EC2 instance | Least-privilege policy scoped strictly to project DynamoDB table/index ARNs and project SNS topic ARNs |
| **Amazon DynamoDB** | Serverless NoSQL database storing all 6 tables | Accessed via Boto3; local development uses DynamoDB Local (`http://localhost:8000`) |
| **Amazon SNS** | Event notifications for order placement, restaurant acceptance/rejection, prep, ready, pickup, and delivery | Configurable topic ARNs (`SNS_ORDER_TOPIC_ARN`, `SNS_DELIVERY_TOPIC_ARN`); non-PII messages only |

---

## 8. API Endpoint Plan Summary

*(Full request/response schemas and status codes are documented in [API_DOCUMENTATION.md](./API_DOCUMENTATION.md).)*

- **Auth (`/api/v1/auth`):** `POST /register`, `POST /login`, `POST /logout`, `GET /me`, `POST /refresh`
- **Customers (`/api/v1/customers`):** `GET /profile`, `PUT /profile`
- **Restaurants (`/api/v1/restaurants`):** `GET /` (list/search open restaurants), `GET /<id>`, `POST /` (create restaurant profile), `GET /me/profile`, `PUT /me/profile`, `GET /me/stats`, `GET /me/orders`
- **Menus (`/api/v1/menus`):** `GET /restaurant/<restaurant_id>`, `GET /categories`, `GET /search`, `POST /`, `PUT /<menu_id>`, `PATCH /<menu_id>/availability`, `DELETE /<menu_id>`
- **Orders (`/api/v1/orders`):** `POST /` (place order), `GET /my-orders`, `GET /<order_id>`, `GET /<order_id>/tracking`, `PATCH /<order_id>/cancel`, `PATCH /<order_id>/status` (restaurant status transitions)
- **Deliveries (`/api/v1/deliveries`):** `GET /available`, `GET /my-deliveries`, `GET /history`, `POST /<order_id>/accept`, `PATCH /<delivery_id>/status` (`PICKED_UP`, `OUT_FOR_DELIVERY`, `DELIVERED`)
- **Notifications (`/api/v1/notifications`):** `GET /`, `PATCH /<notification_id>/read`, `PATCH /read-all`

---

## 9. Planned Development Folder Structure

```text
AWS Project/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── extensions.py
│   │   ├── aws/
│   │   │   ├── __init__.py
│   │   │   ├── dynamodb.py
│   │   │   ├── sns.py
│   │   │   └── init_db.py
│   │   ├── middleware/
│   │   │   ├── __init__.py
│   │   │   ├── auth_middleware.py
│   │   │   └── error_handler.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── user_model.py
│   │   │   ├── restaurant_model.py
│   │   │   ├── menu_model.py
│   │   │   ├── order_model.py
│   │   │   ├── delivery_model.py
│   │   │   └── notification_model.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── auth_routes.py
│   │   │   ├── customer_routes.py
│   │   │   ├── restaurant_routes.py
│   │   │   ├── menu_routes.py
│   │   │   ├── order_routes.py
│   │   │   ├── delivery_routes.py
│   │   │   └── notification_routes.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── auth_service.py
│   │   │   ├── restaurant_service.py
│   │   │   ├── menu_service.py
│   │   │   ├── order_service.py
│   │   │   ├── delivery_service.py
│   │   │   └── notification_service.py
│   │   └── utils/
│   │       ├── __init__.py
│   │       ├── validators.py
│   │       ├── helpers.py
│   │       └── constants.py
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_auth.py
│   │   ├── test_restaurants_menus.py
│   │   ├── test_orders.py
│   │   ├── test_deliveries.py
│   │   └── test_notifications_security.py
│   ├── .env.example
│   ├── requirements.txt
│   └── run.py
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   │   ├── common/
│   │   │   ├── customer/
│   │   │   ├── restaurant/
│   │   │   └── delivery/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── layouts/
│   │   ├── pages/
│   │   │   ├── auth/
│   │   │   ├── customer/
│   │   │   ├── restaurant/
│   │   │   └── delivery/
│   │   ├── routes/
│   │   ├── services/
│   │   ├── utils/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── index.css
│   ├── package.json
│   └── vite.config.js
├── deployment/
│   ├── nginx/
│   ├── systemd/
│   └── iam/
├── API_DOCUMENTATION.md
├── AWS_DEPLOYMENT_GUIDE.md
├── DATABASE_SCHEMA.md
├── DEVELOPMENT_PROGRESS.md
├── IAM_POLICY_GUIDE.md
├── PROJECT_ARCHITECTURE.md
├── README.md
├── TESTING_REPORT.md
└── .gitignore
```

---

## 10. 14-Phase Development Roadmap

| Phase | Title | Key Deliverable & Verification Gate |
|---|---|---|
| **1** | Project Analysis & Architecture | Architecture, DB schema, API plan, and progress tracker docs |
| **2** | Folder Structure & Environment Setup | Backend/frontend scaffolding, `.env.example`, `.gitignore`, dependency installation & smoke check |
| **3** | Frontend Design & Dashboard Implementation | Design system, layouts, customer/restaurant/delivery UI views, responsive check & Vite build |
| **4** | Flask Application & REST API Development | App factory, blueprints, config, validation, error handling, health check & API route tests |
| **5** | JWT Authentication & Role-Based Access | Registration, login, logout, password hashing, RBAC decorators & auth unit tests |
| **6** | DynamoDB Integration | Boto3 client, `init_db.py`, table models, local/mocked DynamoDB CRUD tests |
| **7** | Restaurant & Menu Management | Restaurant profile/stats, menu CRUD, availability & frontend integration tests |
| **8** | Customer Cart & Ordering System | Cart flow, server-side price validation, order placement/cancellation & end-to-end order tests |
| **9** | Delivery Assignment & Status Tracking | Delivery claim/accept, atomic assignment, pickup/delivery transitions & live polling tracker |
| **10** | SNS Notification Integration | `SNSService`, sanitized topic payloads, in-app notification feed & mocked SNS tests |
| **11** | Security & IAM Configuration | Least-privilege IAM policy templates, CORS/JWT hardening, ownership audit & security tests |
| **12** | Complete Application Testing | Full pytest suite (mocked AWS / DynamoDB Local) + frontend build/validation + `TESTING_REPORT.md` |
| **13** | AWS EC2 Deployment | Ubuntu EC2, Gunicorn, Nginx, systemd, IAM Instance Profile, DynamoDB/SNS setup (user-confirmed) |
| **14** | Documentation & GitHub Submission | Finalize `README.md`, guides, screenshots placeholders, and clean repo verification |
