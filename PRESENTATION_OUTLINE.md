# PRESENTATION OUTLINE & SPEAKER NOTES — MCA Project Demo

## Slide 1: Title Slide
- **Visual:** Project Title (`Next-Gen Online Food Delivery Platform — CraveCloud`), Stack badges (Flask, React, Tailwind, AWS DynamoDB, SNS, EC2, IAM), Student & Guide names.
- **Speaker Notes:** Introduce CraveCloud as a production-structured cloud food delivery platform connecting Customers, Restaurants, Delivery Partners, and Administrators.

## Slide 2: Problem Statement
- **Visual:** Gaps in basic clones (trusting client prices, shared databases, race conditions on pickup claims, hardcoded AWS keys).
- **Speaker Notes:** Highlight why we engineered server-side checkout pricing, atomic DynamoDB transactions, and secretless EC2 IAM profiles.

## Slide 3: Objectives
- **Visual:** 4 roles, zero-scan DynamoDB GSIs, event-driven SNS alerts, governance & operational analytics.
- **Speaker Notes:** Walk through the architectural goals achieved across 14 phases.

## Slide 4: Proposed Solution & High-Level Architecture
- **Visual:** Client Browser → Nginx (Static SPA + `/api` proxy) → Gunicorn/Flask → DynamoDB (8 tables) & SNS Topic.
- **Speaker Notes:** Explain same-origin `/api` proxy allowing secure HttpOnly cookies paired with CSRF protection.

## Slide 5: Technology Stack
- **Visual:** Frontend (React 19, Vite, Tailwind, Axios), Backend (Flask, Marshmallow, Boto3, Gunicorn), AWS (EC2, DynamoDB, SNS, IAM).
- **Speaker Notes:** Briefly justify Flask Application Factory modularity and DynamoDB single-digit-millisecond key lookups.

## Slide 6: Major Application Modules
- **Visual:** 6 cards: Auth & RBAC, Restaurant/Menu, Cart/Checkout, Delivery Dispatch, SNS Outbox, Admin Governance & BI.

## Slide 7: Customer Workflow
- **Visual:** Browse → Search/Filter → Cart (single-kitchen guard) → Checkout Preview → Order Confirmation (`PENDING`) → Live Milestones.
- **Speaker Notes:** Emphasize server-computed totals and purchase-time price snapshots.

## Slide 8: Restaurant Owner Workflow
- **Visual:** Kitchen Profile → Menu CRUD (`Available` / `Unavailable` / `Out of Stock`) → Incoming Queue → `Accept` → `Preparing` → `Ready for Pickup`.

## Slide 9: Delivery Partner Workflow
- **Visual:** Available Pool (PII masked) → Atomic `Accept` (`409` on race) → `Picked Up` → `In Transit` → `Delivered` → History.
- **Speaker Notes:** Explain pre-assignment PII privacy and `ConditionExpression` concurrency safety.

## Slide 10: Admin Governance & Analytics Workflow
- **Visual:** Server-only CLI provisioning → User/Kitchen/Partner suspension → Immutable Audit Logs → BI Trends & Formula-Safe CSV Export.

## Slide 11: AWS Services & Transactional Outbox
- **Visual:** DynamoDB + SNS + IAM Role + EC2 flow showing `OUTBOX#<event_id>` retry recovery.
- **Speaker Notes:** Explain how failed SNS calls never roll back committed customer orders.

## Slide 12: Database Design (8 DynamoDB Tables)
- **Visual:** Table list & key GSIs (`email-index`, `customer-orders-index`, `status-orders-index`, `partner-deliveries-index`, etc.).

## Slide 13: Security Controls
- **Visual:** HttpOnly JWT + CSRF, Werkzeug hashing, RBAC, IDOR guards, CSV formula escaping, least-privilege `infra/iam/`.

## Slide 14: Testing & Quality Verification
- **Visual:** `51/51` Pytest checks (Moto AWS mocks), `vite build`, and multi-role Playwright browser E2E verification.

## Slide 15: Demo Walkthrough / Screenshots Placeholder
- **Visual:** `[Insert captured screenshots from Customer Checkout, Restaurant Orders, Delivery Details, Admin Overview, and BI Analytics]`

## Slide 16: Limitations & AWS Cost Discipline
- **Visual:** No live payment gateway, manual courier transitions (no GPS), in-memory JTI blocklist, pending live EC2 deployment approval.

## Slide 17: Future Scope
- **Visual:** Razorpay/Stripe settlement, WebSocket live map tracking, DynamoDB/Redis JTI store, CI/CD automated deployment.

## Slide 18: Conclusion & Q&A
- **Visual:** Summary of verified deliverables & thank you note.
