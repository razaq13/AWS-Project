# USER GUIDE — Next-Gen Online Food Delivery Platform

Welcome to **CraveCloud**, the Next-Gen Online Food Delivery Platform supporting Customers, Restaurant Owners, Delivery Partners, and Platform Administrators.

---

## 1. Getting Started & Registration

1. Open `/register` to create an account for your role:
   - **Customer:** Enter full name, email, phone, delivery address, and a strong password (minimum 8 characters with uppercase, lowercase, and numeric characters).
   - **Restaurant Owner:** Enter owner name, restaurant name, cuisine type, phone, restaurant address, and password. Your kitchen profile is provisioned automatically in DynamoDB.
   - **Delivery Partner:** Enter full name, email, phone, operating address, and password.
2. Open `/login` to sign in. Note: Demo credential fill buttons prefill sample local/testing accounts when sample data is seeded.

---

## 2. Customer Guide

1. **Dashboard (`/customer/dashboard`):** View active orders, completed orders count, open kitchens, and cart subtotal.
2. **Browse Restaurants & Menus (`/customer/restaurants` & `/customer/search`):** Search kitchens by name or cuisine, filter food categories (`Biryani`, `Pizza`, `Burgers`, etc.), and view available dishes (`UNAVAILABLE` and `OUT_OF_STOCK` dishes cannot be ordered).
3. **Shopping Cart (`/customer/cart`):** Adjust quantities (`+`/`-`), remove dishes, or clear cart. Carts enforce one restaurant per order (prompting confirmation to start a new cart if mixing kitchens) and persist in DynamoDB.
4. **Checkout & Order Placement (`/customer/checkout`):** Verify delivery address, select Cash on Delivery (`COD`) or clearly labelled demo payment options, review backend-verified subtotal/delivery fee/taxes, and click **Place Order**.
5. **Order Confirmation & Tracking (`/customer/orders` & `/customer/orders/:orderId`):** View confirmation receipts, inspect order milestones (`Pending` → `Accepted` → `Preparing` → `Ready for Pickup` → `Picked Up` → `In Transit` → `Delivered`), see assigned delivery partner name, or cancel an eligible pending order.
6. **Notifications & Profile (`/customer/profile`):** Click the top-bar **Bell icon** to view alerts, mark individual/all notifications read, or pause/resume alerts. Update contact details and default address under **Profile**.

---

## 3. Restaurant Owner Guide

1. **Overview (`/restaurant/dashboard`):** Monitor total orders, today's orders, pending queue, completed orders, gross item subtotal, and Open/Closed toggle.
2. **Menu Management (`/restaurant/menu`):** Add dishes (name, description, category, price > 0, HTTP/HTTPS image URL, availability status), edit items, delete items, or switch between `Available`, `Unavailable`, and `Out of Stock`.
3. **Orders (`/restaurant/orders`):** Accept or reject incoming `Pending` orders, move accepted orders to `Preparing`, and mark them `Ready for Pickup` so delivery partners can claim them. View courier assignment and completion status in card details.
4. **Profile (`/restaurant/profile`):** Update kitchen description, cuisine, contact phone, address, image URL, and Open/Closed status.

---

## 4. Delivery Partner Guide

1. **Overview (`/delivery/dashboard`):** Review available pickups, active deliveries, completed deliveries, and recent assignments.
2. **Assignments (`/delivery/assignments`):** Review **Available for Pickup** cards (customer PII and street address stay hidden until acceptance), click **Accept Delivery** to claim an order atomically, and advance active trips.
3. **Delivery Details (`/delivery/orders/:orderId`):** View restaurant pickup address and customer drop-off details, follow the timeline, and update milestones strictly in sequence: **Mark Picked Up** → **Mark In Transit** → **Mark Delivered**.
4. **Delivery History & Profile (`/delivery/history`, `/delivery/profile`):** Browse paginated completed trips and update vehicle details / operating zone / availability.
