#!/usr/bin/env bash
# Health verification script for EC2 deployment
set -euo pipefail

SERVICE_NAME="food-delivery-api"

echo "Checking systemd service: ${SERVICE_NAME}..."
systemctl is-active --quiet "${SERVICE_NAME}"
echo "  -> ${SERVICE_NAME} is ACTIVE"

echo "Checking Nginx..."
systemctl is-active --quiet nginx
echo "  -> nginx is ACTIVE"

echo "Checking Gunicorn local API (/api/health)..."
curl -fsS http://127.0.0.1:5000/api/health
echo ""

echo "Checking Nginx reverse-proxied API (/api/health/ready)..."
curl -fsS http://127.0.0.1/api/health/ready
echo ""

echo "Checking frontend SPA index..."
curl -fsSI http://127.0.0.1/ | head -n 1

echo "All deployment health checks passed."
