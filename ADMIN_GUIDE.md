# ADMINISTRATOR GUIDE — Platform Governance & BI Reporting

**Target Role:** `ADMIN`  
**Dashboard Base Route:** `/admin/dashboard`

---

## 1. Secure Administrator Provisioning

Administrators **cannot** self-register through `/register` or public APIs. Always provision admin accounts from the backend host/CLI:

```powershell
cd "c:\Users\adnan\OneDrive\Desktop\AWS Project\backend"
.\.venv\Scripts\python.exe -m scripts.create_admin --email admin@yourdomain.local --name "Platform Admin" --phone "+91 98000 11223"
```
You will be prompted to enter and confirm a strong password (minimum 8 chars, mixed case + digit). Log in via `/login` using those credentials.

---

## 2. Admin Portal Modules

1. **Overview (`/admin/dashboard`):** View total customers, restaurants, delivery partners, total/pending/completed/cancelled orders, active deliveries, recent orders, recent audit activity, and read-only runtime configuration (`AWS_REGION`, `SNS_ENABLED`, `DEFAULT_DELIVERY_FEE`).
2. **User Management (`/admin/users`):** Filter accounts by role or search query, and **Suspend** or **Activate** user accounts. Suspended users lose access immediately across APIs and login. Self-deactivation of your own active admin account is blocked (`409 Conflict`).
3. **Restaurant Management (`/admin/restaurants`):** Inspect registered kitchens and **Suspend** or **Activate** them. Suspending a restaurant hides it from customer browsing and blocks new orders while keeping historical order records intact.
4. **Delivery Partner Management (`/admin/delivery-partners`):** Monitor courier active/completed delivery counts and activate/suspend partner accounts while preserving delivery history.
5. **Order Monitoring (`/admin/orders`):** Search and filter orders across statuses (`PENDING` through `DELIVERED`/`CANCELLED`), inspect item snapshots, and verify delivery partner dispatch status.
6. **Audit Logs (`/admin/audit-logs`):** Review the append-only security log stored in `FoodDelivery_AuditLogs` (records cannot be edited or deleted via UI/APIs).
7. **Analytics & BI Reports (`/admin/analytics`):**
   - Filter metrics dynamically via UTC windows (`Today`, `Last 7 Days`, `Last 30 Days`, `Last 90 Days`, or `Custom Range`) and trend grouping (`day`, `week`, `month`).
   - Monitor Order Trends, **Gross Order Value** (`COD` / demo totals—not audited gateway settlement), Average Order Value, Completion Rate, Delivery Duration (excludes missing timestamps), Restaurant Performance, and anonymized Customer Activity.
   - Export formula-injection-safe CSV reports (`Summary`, `Orders`, `Restaurants`, `Delivery`, `Customers`).
