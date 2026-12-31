# AWS DEPLOYMENT GUIDE

This document indexes the complete AWS EC2, IAM, DynamoDB, and SNS deployment documentation for the **Next-Gen Online Food Delivery Platform**:

- **EC2 Setup, Cost Safety Plan, Gunicorn/systemd/Nginx & Rollback:** See [`DEPLOYMENT_GUIDE.md`](./DEPLOYMENT_GUIDE.md)
- **IAM Policies & EC2 Instance Profile Attachment:** See [`IAM_POLICIES.md`](./IAM_POLICIES.md) & JSON policy templates in [`infra/iam/`](./infra/iam/)
- **DynamoDB Local & AWS SNS Configuration:** See [`AWS_SETUP.md`](./AWS_SETUP.md)
- **Production Security & TLS Guide:** See [`SECURITY.md`](./SECURITY.md)
- **Deployment & Proxy Artifacts:** See [`deploy/`](./deploy/) (`deploy.sh`, `health_check.sh`, `gunicorn.conf.py`, `nginx-food-delivery.conf`, `food-delivery-api.service`, `security-group-rules.json`)

> **Deployment Status:** Deployment configurations, IAM policies, and readiness health checks (`/api/health`, `/api/health/ready`) are verified locally via automated tests. Live EC2 provisioning in AWS remains pending explicit user approval for AWS resource creation and cost monitoring.
