# SECURITY AUDIT REPORT

**Platform:** Next-Gen Online Food Delivery Platform  
**Audit Date:** 2026-12-10  
**Scope:** Backend Flask API, React Frontend, DynamoDB Repositories, SNS Client, IAM Templates, Deployment Configs

---

## 1. Security Controls Verified

| Area | Control Implemented | Verification Status |
|---|---|---|
| **Password Storage** | Werkzeug salted hashing; `UserRepository.sanitize()` omits `password_hash` from all responses | Verified (`test_auth_rbac.py`, `test_users_notifications.py`) |
| **JWT & Cookie Security** | HttpOnly cookies + `X-CSRF-TOKEN` double-submit (`JWT_COOKIE_CSRF_PROTECT=true`), token expiration (`15m` access / `7d` refresh), logout JTI blocklist | Verified (`test_auth_rbac.py`) |
| **RBAC & Privilege Escalation** | `@role_required(...)` on all role routes; public signup rejects unknown `role` field (`422`); `/api/users/profile` rejects `role` modification (`403`); `ADMIN` provisioned strictly via server CLI | Verified (`test_admin_dashboard.py`) |
| **Resource Ownership (IDOR Prevention)** | Customer/Restaurant/Delivery/Notification endpoints verify caller ownership (`403` / `404`); pre-assignment deliveries mask customer PII; admin cannot self-suspend | Verified across 6 test modules |
| **Financial & Cart Integrity** | Prices, subtotals, fees, and taxes calculated server-side from DynamoDB menus; order records snapshot purchase-time prices; atomic `TransactWriteItems` prevents race conditions & double-claims | Verified (`test_cart_checkout_orders.py`, `test_delivery_management.py`) |
| **CSV Formula Injection** | `sanitize_csv_cell()` prepends `'` to values starting with `=`, `+`, `-`, `@`, `\t`, or `\r` | Verified (`test_analytics.py`) |
| **SNS Privacy Guard** | Public SNS payloads exclude customer street addresses, names, emails, phones, tokens, and passwords | Verified (`test_sns_notifications.py`) |
| **Secrets & Production Guard** | `.env*` & keys gitignored; `validate_production_config()` blocks weak/placeholder secrets and `*` CORS when `STRICT_PRODUCTION_VALIDATION=true`; HTTP security headers set in Flask & Nginx | Verified (`test_production_readiness.py`) |
| **AWS IAM & Network Least Privilege** | `infra/iam/` scopes DynamoDB to `FoodDelivery_*` tables/indexes (no `Scan`, no `DeleteTable`, no `*`) and SNS to `sns:Publish`; `deploy/security-group-rules.json` restricts SSH (`22`) to admin IP/32 | Verified (`test_production_readiness.py`) |

---

## 2. Issues Found & Fixed During Phase 14 Audit

1. **Leftover Demo Context in `CustomerProfile.jsx`:** Customer Profile previously used `DemoContext` instead of real backend persistence. **Fixed:** Rewired `CustomerProfile.jsx` to `userService.getProfile()` & `userService.updateProfile()`, switched `RegisterPage.jsx` away from `sampleData.js`, and removed `DemoProvider` from `App.jsx`.
2. **Production Env Sync on `create_app()`:** Previously `ProductionConfig` evaluated secrets only once at module import time. **Fixed:** Added runtime env synchronization and expanded placeholder secret detection in `config.py` / `__init__.py`.

---

## 3. Remaining Known Limitations

1. **In-Memory JWT Blocklist:** `REVOKED_JTIS` currently lives in Python process memory (`extensions.py`), meaning a single-worker/process restart clears revoked tokens prior to expiration; moving revoked JTIs to DynamoDB or Redis is recommended for multi-worker/HA scaling.
2. **HTTPS Pending Custom Domain on EC2:** TLS termination with Let's Encrypt requires a custom domain pointed at EC2; bare-IP HTTP testing temporarily requires `JWT_COOKIE_SECURE=false`.
3. **Demo/COD Checkout Only:** Real payment gateway settlement is intentionally excluded in this version.
4. **Live Dependency Vulnerability Audit (`pip-audit` / `npm audit`):** Not executed inside the offline sandbox environment; recommend running `npm audit` and `pip check` on an internet-connected host prior to production launch.
