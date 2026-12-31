# DEPLOYMENT GUIDE — AWS EC2 (Ubuntu) + Nginx + Gunicorn

**Application:** Next-Gen Online Food Delivery Platform  
**Deployment Files:** [`deploy/`](./deploy/) & [`infra/iam/`](./infra/iam/)  
**Recommended Region:** `ap-south-1` (Mumbai) or nearest region matching your DynamoDB/SNS resources

> **Current Status:** All production artifacts, systemd/Nginx/Gunicorn configs, IAM policies, and deployment scripts are prepared and verified locally. Live EC2 provisioning requires explicit AWS cost approval (see Section 1).

---

## 1. Proposed AWS Deployment Plan & Cost Safety Checklist

> ⚠️ **Important Cost Notice:** Promotional credits **do not guarantee** all services or usage are free. Public IPv4 addresses, EBS volumes, data transfer, on-demand DynamoDB/SNS traffic above free thresholds, and running EC2 instances incur charges. Configure an **AWS Budgets** monthly spend alert (e.g., `$5` USD threshold) before launching resources.

| # | Resource Name | AWS Service | Region | Purpose | Cost & Credit Notes | Stop / Delete Procedure |
|---|---|---|---|---|---|---|
| 1 | `cravecloud-ec2-host` | Amazon EC2 (`t3.micro` or `t4g.micro` Ubuntu 24.04 LTS, 20 GB gp3 EBS) | `ap-south-1` | Host Nginx + React static build + Gunicorn Flask API | Hourly compute + EBS storage + Public IPv4 charges; verify current account eligibility/pricing; may draw from promotional credits | **Stop** instance in EC2 Console when not demoing (**EBS & snapshots continue billing while stopped**); **Terminate** instance & delete Elastic IP to stop all compute/IP/EBS charges |
| 2 | `cravecloud-ec2-sg` | VPC Security Group | `ap-south-1` | Restrict inbound traffic to HTTP (80), HTTPS (443), and SSH (22 from your IP/32 only) | No extra hourly fee | Delete Security Group after terminating EC2 |
| 3 | `cravecloud-ec2-role` | AWS IAM Role & Instance Profile | Global | Grant secretless least-privilege DynamoDB + SNS access | No charge | Detach from EC2 and delete in IAM Console |
| 4 | `FoodDelivery_*` (8 tables) | Amazon DynamoDB (`PAY_PER_REQUEST`) | `ap-south-1` | Persistent NoSQL tables & 13 GSIs | Pay-per-request reads/writes + stored GB/month | Delete tables via `python -m scripts.delete_tables --confirm-delete` or DynamoDB Console when retiring project |
| 5 | `nextgen-food-delivery-events` | Amazon SNS Standard Topic | `ap-south-1` | Event publishing for order & delivery lifecycle | Per-million publishes + email/SMS notification delivery rates | Delete SNS topic & subscriptions in SNS Console |

**Recommended Hardware Baseline:**
- **OS:** Ubuntu Server 24.04 LTS (64-bit x86_64 or ARM64)
- **Compute:** `t3.micro` (2 vCPU, 1 GB RAM) — sufficient for Gunicorn (2 workers) + Nginx static SPA serving; consider adding a 1 GB swap file on Ubuntu if running `npm run build` directly on the instance.
- **Storage:** 20 GB `gp3` EBS root volume.

---

## 2. Step-by-Step Deployment Procedure

### Step 1: Provision IAM Role & Security Group (AWS Console)
1. Follow [`IAM_POLICIES.md`](./IAM_POLICIES.md) to create `cravecloud-ec2-role` using [`infra/iam/ec2-trust-policy.json`](./infra/iam/ec2-trust-policy.json), [`infra/iam/dynamodb-policy.json`](./infra/iam/dynamodb-policy.json), and [`infra/iam/sns-policy.json`](./infra/iam/sns-policy.json).
2. Create Security Group `cravecloud-ec2-sg` matching [`deploy/security-group-rules.json`](./deploy/security-group-rules.json):
   - Inbound `80/tcp` from `0.0.0.0/0`
   - Inbound `443/tcp` from `0.0.0.0/0`
   - Inbound `22/tcp` from `<YOUR_PUBLIC_IP>/32` **only**

### Step 2: Launch EC2 Instance
1. Launch an Ubuntu 24.04 LTS `t3.micro` instance in `ap-south-1`.
2. Select your SSH key pair, attach `cravecloud-ec2-sg`, and set **IAM instance profile = `cravecloud-ec2-role`** with **IMDSv2 Required**.

### Step 3: Install Server Runtime Packages (Ubuntu EC2 SSH)
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-venv python3-pip nginx git curl
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs
```

### Step 4: Clone Code & Configure Production Environment
```bash
sudo mkdir -p /opt/cravecloud
sudo chown -R ubuntu:ubuntu /opt/cravecloud
git clone <YOUR_GITHUB_REPO_URL> /opt/cravecloud

cp /opt/cravecloud/backend/.env.production.example /opt/cravecloud/backend/.env
nano /opt/cravecloud/backend/.env
# Fill SECRET_KEY, JWT_SECRET_KEY, AWS_REGION, SNS_TOPIC_ARN, CORS_ORIGINS
# Leave AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY UNSET!
```

### Step 5: Run Automated Deployment & Health Verification
```bash
cd /opt/cravecloud
sudo bash deploy/deploy.sh
```
This script validates `.env` permissions (`chmod 600`), creates `.venv`, installs dependencies (including `gunicorn`), provisions DynamoDB tables idempotently (`scripts.create_tables`), builds the Vite SPA (`VITE_API_BASE_URL=/api`), configures Nginx + `food-delivery-api.service`, restarts services, and executes `deploy/health_check.sh`.

Optional sample data seeding on initial setup:
```bash
cd /opt/cravecloud/backend
.venv/bin/python -m scripts.seed_data
```

### Step 6: Configure HTTPS (When Domain Is Available)
```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.example.com
```
Ensure `backend/.env` has `JWT_COOKIE_SECURE=true` and `CORS_ORIGINS=https://your-domain.example.com`, then run `sudo systemctl restart food-delivery-api`.

---

## 3. Monitoring & Troubleshooting

- **Systemd Service Status & Logs:**
  ```bash
  sudo systemctl status food-delivery-api
  sudo journalctl -u food-delivery-api -n 100 --no-pager
  ```
- **Nginx Logs:**
  ```bash
  sudo tail -n 100 /var/log/nginx/error.log
  sudo tail -n 100 /var/log/nginx/access.log
  ```
- **Resource Usage & Health Probes:**
  ```bash
  bash /opt/cravecloud/deploy/health_check.sh
  free -h && df -h && uptime
  ```
- **AWS CloudWatch:** Enable basic EC2 CPU/StatusCheck alarms in AWS Console (`CloudWatch -> Alarms`) at no extra cost for standard 5-minute basic metrics.

---

## 4. Rollback Procedure

If a new release introduces an issue:
```bash
cd /opt/cravecloud
git log --oneline -n 5
git checkout <PREVIOUS_STABLE_COMMIT>
sudo bash deploy/deploy.sh
```
Confirm recovery with `bash /opt/cravecloud/deploy/health_check.sh`.
