#!/usr/bin/env bash
# Safe, repeatable Ubuntu EC2 deployment script for CraveCloud
set -euo pipefail

APP_ROOT="${APP_ROOT:-/opt/cravecloud}"
WEB_ROOT="${WEB_ROOT:-/var/www/cravecloud/frontend}"
SERVICE_NAME="food-delivery-api"

echo "=== [1/7] Checking prerequisites and environment file ==="
if [ ! -f "$APP_ROOT/backend/.env" ]; then
  echo "ERROR: Missing $APP_ROOT/backend/.env. Copy backend/.env.production.example and populate secrets first."
  exit 1
fi
chmod 600 "$APP_ROOT/backend/.env"
chown www-data:www-data "$APP_ROOT/backend/.env"

echo "=== [2/7] Setting up Python virtual environment & backend dependencies ==="
cd "$APP_ROOT/backend"
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

echo "=== [3/7] Ensuring DynamoDB tables exist via IAM instance profile ==="
.venv/bin/python -m scripts.create_tables

echo "=== [4/7] Building React frontend production bundle ==="
cd "$APP_ROOT/frontend"
if [ ! -f ".env.production" ] && [ -f ".env.production.example" ]; then
  cp .env.production.example .env.production
fi
npm ci
npm run build

echo "=== [5/7] Publishing static frontend build to Nginx directory ==="
sudo mkdir -p "$WEB_ROOT"
sudo rm -rf "$WEB_ROOT/dist"
sudo cp -r "$APP_ROOT/frontend/dist" "$WEB_ROOT/dist"
sudo chown -R www-data:www-data "$WEB_ROOT"

echo "=== [6/7] Installing systemd service & Nginx config ==="
sudo cp "$APP_ROOT/deploy/food-delivery-api.service" "/etc/systemd/system/${SERVICE_NAME}.service"
sudo cp "$APP_ROOT/deploy/nginx-food-delivery.conf" "/etc/nginx/sites-available/cravecloud"
sudo ln -sf /etc/nginx/sites-available/cravecloud /etc/nginx/sites-enabled/cravecloud
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t

echo "=== [7/7] Restarting services and running health check ==="
sudo systemctl daemon-reload
sudo systemctl enable "${SERVICE_NAME}"
sudo systemctl restart "${SERVICE_NAME}"
sudo systemctl reload nginx

bash "$APP_ROOT/deploy/health_check.sh"
echo "Deployment completed cleanly."
