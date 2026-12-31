# IAM POLICIES — Least-Privilege AWS Access Guide

**Platform:** Next-Gen Online Food Delivery Platform  
**Policy Directory:** [`infra/iam/`](./infra/iam/)  
**Runtime Authentication Method:** Amazon EC2 IAM Instance Profile (`cravecloud-ec2-instance-profile`)

> Never attach `AdministratorAccess`, `AmazonDynamoDBFullAccess`, `AmazonSNSFullAccess`, or wildcard `"Resource": "*"` policies to the application runtime role. Never embed `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` inside `.env` or source files on EC2.

---

## 1. Policy Templates Created

| File | Policy Purpose | Attached To |
|---|---|---|
| [`infra/iam/ec2-trust-policy.json`](./infra/iam/ec2-trust-policy.json) | Allows `ec2.amazonaws.com` to assume the runtime IAM role via STS | Trust Relationship of `cravecloud-ec2-role` |
| [`infra/iam/dynamodb-policy.json`](./infra/iam/dynamodb-policy.json) | Scoped CRUD, Query, BatchGet, and `TransactWriteItems` ONLY on `FoodDelivery_*` tables and `/index/*` GSIs | Permissions policy on `cravecloud-ec2-role` |
| [`infra/iam/sns-policy.json`](./infra/iam/sns-policy.json) | Grants ONLY `sns:Publish` on the configured SNS topic ARN | Permissions policy on `cravecloud-ec2-role` |
| [`infra/iam/application-role-policy.json`](./infra/iam/application-role-policy.json) | Combined single inline/managed policy containing both scoped DynamoDB and SNS statements | Alternative single-policy attachment on `cravecloud-ec2-role` |

---

## 2. Why Certain Actions Are Excluded

- **No `dynamodb:Scan`:** Application lookups use primary keys and GSIs (`email-index`, `owner-index`, `customer-orders-index`, `restaurant-orders-index`, `delivery-partner-orders-index`, `status-orders-index`, `partner-deliveries-index`, `user-notifications-index`, `outbox-status-index`).
- **No `dynamodb:CreateTable` / `DeleteTable`:** Provision tables manually during initial setup with an admin/deploy operator role, not from the web application's long-running runtime role.
- **No `sns:CreateTopic` / `DeleteTopic` / `Subscribe`:** Runtime Flask only publishes to pre-created topic ARN(s) via `sns:Publish`.

---

## 3. Manual Setup in AWS Console

Before attaching, replace `<AWS_REGION>`, `<AWS_ACCOUNT_ID>`, and `<SNS_TOPIC_NAME>` inside the JSON files with your actual region (for example `ap-south-1`), 12-digit AWS account ID, and SNS topic name.

1. Open **AWS Console -> IAM -> Policies -> Create policy -> JSON**.
2. Create `CraveCloud-DynamoDB-LeastPrivilege` using `infra/iam/dynamodb-policy.json`.
3. Create `CraveCloud-SNS-Publish-Only` using `infra/iam/sns-policy.json`.
4. Open **IAM -> Roles -> Create role**:
   - Trusted entity type: **AWS service** -> Use case: **EC2** (matches `infra/iam/ec2-trust-policy.json`).
   - Attach **only** `CraveCloud-DynamoDB-LeastPrivilege` and `CraveCloud-SNS-Publish-Only`.
   - Name the role `cravecloud-ec2-role` (AWS automatically creates the matching instance profile).
5. When launching or updating your EC2 instance, set **Advanced details -> IAM instance profile** to `cravecloud-ec2-role` (prefer **IMDSv2 required**).
