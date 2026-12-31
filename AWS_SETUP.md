# AWS SETUP — Amazon DynamoDB & Amazon SNS Configuration Guide

**Platform:** Next-Gen Online Food Delivery Platform  
**Default Region:** `ap-south-1` (configurable via `AWS_REGION`)  
**Important Security Policy:** Never commit AWS access keys, secret keys, private certificates, or account IDs into source control. Never run destructive provisioning commands without explicit user confirmation.

---

## 1. Local Development Without Real AWS Charges

### DynamoDB Local or Moto
- Set `DYNAMODB_ENDPOINT_URL=http://localhost:8000` in `backend/.env` when running DynamoDB Local.
- Provision all 7 tables cleanly with:
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m scripts.create_tables
  .\.venv\Scripts\python.exe -m scripts.seed_data
  ```
- Automated pytest suites use `moto` (`@mock_aws`) automatically (`TestingConfig` overrides `DYNAMODB_ENDPOINT_URL=None`).

### AWS SNS Disabled Mode (Default)
In `backend/.env`:
```ini
SNS_ENABLED=false
SNS_TOPIC_ARN=
SNS_ORDER_TOPIC_ARN=
SNS_DELIVERY_TOPIC_ARN=
```
When `SNS_ENABLED=false`:
- Business events still write idempotent outbox lock records (`OUTBOX#<event_id>`) and recipient in-app notifications into `FoodDelivery_Notifications`.
- `SnsClient.publish_event()` skips external AWS SNS API calls cleanly and records `outbox_status = "DISABLED"`.
- Zero AWS charges are incurred locally.

---

## 2. AWS SNS Notification Architecture

```
Business Service (OrderService / DeliveryService)
   │  (only AFTER DynamoDB commit succeeds)
   ▼
NotificationService.emit_event()
   ├──► DynamoDB TransactWriteItems (`FoodDelivery_Notifications`)
   │       ├── Put `OUTBOX#<event_id>` (ConditionExpression: attribute_not_exists)
   │       └── Put recipient `NOTIF-...` items (respecting user preferences)
   └──► SnsClient.publish_event() (Boto3 SNS Client, bounded retries)
           ├── Success ──► Update Outbox `PUBLISHED` + `sns_message_id`
           └── Failure ──► Log error, mark Outbox `FAILED` (order remains intact!)
```

### Supported Event Types & Safe Payloads
- `ORDER_PLACED`
- `ORDER_ACCEPTED`
- `ORDER_REJECTED`
- `ORDER_CANCELLED`
- `ORDER_READY`
- `DELIVERY_ASSIGNED`
- `ORDER_PICKED_UP`
- `ORDER_IN_TRANSIT`
- `ORDER_DELIVERED`

**PII Protection:** Public SNS messages contain **only non-PII event metadata** (`event_id`, `event_type`, `order_id`, `customer_id`, `restaurant_id`, `delivery_partner_id`, `status`, `timestamp`). Names, street addresses, emails, phone numbers, passwords, and JWT tokens are never published to SNS topics.

---

## 3. Production Topic & Subscription Setup (AWS Console / CLI Reference)

> Run these steps manually in AWS only when ready to deploy to AWS.

1. **Create Standard SNS Topic(s):**
   - Example general topic: `nextgen-food-delivery-events`
   - Optional domain-specific topics: `nextgen-order-events`, `nextgen-delivery-events`
2. **Copy Topic ARN(s) into Production `backend/.env`:**
   ```ini
   AWS_REGION=ap-south-1
   SNS_ENABLED=true
   SNS_TOPIC_ARN=arn:aws:sns:<region>:<account-id>:<topic-name>
   SNS_ORDER_TOPIC_ARN=
   SNS_DELIVERY_TOPIC_ARN=
   SNS_MAX_RETRIES=3
   SNS_RETRY_BASE_DELAY=0.2
   ```
3. **Email & SMS Subscription Workflow:**
   - **Email Subscriptions:** Add an Email subscription in the AWS SNS Console. AWS sends a confirmation link to that inbox; **delivery stays `PendingConfirmation` until the recipient clicks the confirmation link**.
   - **SMS Subscriptions (Optional):** AWS SNS SMS requires SNS SMS sandbox verification (or production spend limit approval) and verified destination numbers in sandbox mode. Do not send PII or unverified numbers to SMS/SNS endpoints.

---

## 4. Required Least-Privilege IAM Permissions (EC2 Instance Profile — Phase 11)

Ready-to-use JSON policy templates are stored in [`infra/iam/`](./infra/iam/):
- [`infra/iam/ec2-trust-policy.json`](./infra/iam/ec2-trust-policy.json)
- [`infra/iam/dynamodb-policy.json`](./infra/iam/dynamodb-policy.json)
- [`infra/iam/sns-policy.json`](./infra/iam/sns-policy.json)
- [`infra/iam/application-role-policy.json`](./infra/iam/application-role-policy.json)

See [`IAM_POLICIES.md`](./IAM_POLICIES.md) and [`DEPLOYMENT_GUIDE.md`](./DEPLOYMENT_GUIDE.md) for step-by-step AWS Console attachment instructions. Do **not** set `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` on EC2; Boto3 automatically uses the attached EC2 IAM Instance Profile.

---

## 5. Troubleshooting

| Symptom | Likely Cause | Fix |
|---|---|---|
| Outbox items show `FAILED` (`TopicArn` missing) | `SNS_ENABLED=true` with empty `SNS_TOPIC_ARN` | Set valid `SNS_TOPIC_ARN` or set `SNS_ENABLED=false` locally |
| `AuthorizationError` in Flask logs | EC2 IAM role lacks `sns:Publish` on topic ARN | Grant `sns:Publish` on the exact topic ARN in IAM |
| Email subscriber gets no messages | Subscription status is still `PendingConfirmation` | Confirm subscription via email link in AWS SNS Console |
| Outbox stuck in `FAILED` after transient outage | Temporary SNS throttling/5xx | Invoke `NotificationService.retry_outbox_events()` after connectivity recovers |
| User does not receive in-app notifications | User muted notifications in `NotificationBell` / `PUT /api/notifications/preferences` | Re-enable notifications (`{"enabled": true}`) |
