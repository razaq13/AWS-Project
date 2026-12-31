# SECURITY ARCHITECTURE & PRODUCTION HARDENING

## 1. Application & Authentication Controls

- **JWT Transport:** Access & Refresh tokens are issued in **HttpOnly cookies** paired with **CSRF double-submit tokens** (`JWT_COOKIE_CSRF_PROTECT=true`), while supporting Bearer header fallback for API testing.
- **Password Security:** Passwords are hashed via Werkzeug salted PBKDF2/scrypt hashing (`password_hash` is stripped via `UserRepository.sanitize()` on all API responses).
- **Role-Based Access Control (RBAC):** `@role_required(...)` enforces `CUSTOMER`, `RESTAURANT`, `DELIVERY_PARTNER`, and `ADMIN` separation on the backend. Resource ownership is enforced on every profile, restaurant, menu, cart, order, delivery, and notification endpoint.
- **Administrator Provisioning & Audit Governance:** `ADMIN` accounts cannot be created via public registration or profile updates. Provision administrators solely via `python -m scripts.create_admin` with interactive or env-injected strong passwords. Administrators cannot suspend their own active account, and every status governance action is written to immutable `FoodDelivery_AuditLogs` (never storing passwords, JWTs, or AWS secrets).
- **Production Secret Guard:** `backend/app/config.py` includes `validate_production_config()`, blocking startup (`STRICT_PRODUCTION_VALIDATION=true`) if placeholder or weak (`< 32` chars) `SECRET_KEY` / `JWT_SECRET_KEY` values remain or if `SECRET_KEY == JWT_SECRET_KEY`.

---

## 2. EC2 & Network Security

- **Security Group (`deploy/security-group-rules.json`):**
  - Inbound TCP `80` (HTTP) and `443` (HTTPS) open to web clients.
  - Inbound TCP `22` (SSH) restricted strictly to your personal `<YOUR_TRUSTED_PUBLIC_IP>/32`. Never open `0.0.0.0/0` on port 22.
  - Internal ports (`5000` Gunicorn, `5173` Vite, `8000` local DynamoDB) are **never opened inbound**.
- **Reverse Proxy Isolation:** Gunicorn binds strictly to `127.0.0.1:5000`; Nginx sits in front with `ProxyFix` configured in Flask so client IP & `X-Forwarded-Proto` stay accurate.
- **Response Security Headers:** Both Nginx (`deploy/nginx-food-delivery.conf`) and Flask (`app/__init__.py`) set `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`.

---

## 3. Secret Generation, Storage & Rotation

Generate strong distinct secrets on the EC2 server (never commit them):
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```
Lock down server environment permissions:
```bash
chmod 600 /opt/cravecloud/backend/.env
sudo chown www-data:www-data /opt/cravecloud/backend/.env
```
To rotate secrets cleanly:
1. Update `SECRET_KEY` / `JWT_SECRET_KEY` in `/opt/cravecloud/backend/.env`.
2. Run `sudo systemctl restart food-delivery-api` (existing JWTs signed by the old key immediately invalidate, forcing clean re-authentication).

---

## 4. HTTPS / TLS Configuration & Limitations Without a Domain

- **With a Domain Name (Recommended):** Point an `A` record to the EC2 public IP and run Certbot (`sudo certbot --nginx -d your-domain.example.com`). Keep `JWT_COOKIE_SECURE=true` and `CORS_ORIGINS=https://your-domain.example.com` in `backend/.env`.
- **Without a Domain Name (IP-Only Testing):** Automated Let's Encrypt certificates **cannot** be issued for a bare AWS EC2 IPv4 DNS/IP without owning a domain. If testing temporarily over plain HTTP (`http://<EC2_PUBLIC_IP>`):
  - Browsers block `Secure` cookies over non-HTTPS connections (`http://<ip>`), so you must temporarily set `JWT_COOKIE_SECURE=false` and `CORS_ORIGINS=http://<EC2_PUBLIC_IP>` during HTTP IP verification, OR enable a self-signed certificate for local testing only.
  - Do not accept real customer traffic or claim production HTTPS until a real TLS certificate is configured and verified.

---

## 5. Logging Hygiene & SNS Privacy

- Passwords, JWT tokens, AWS keys, and stack traces are never returned to clients (`error_handler.py`) and never published to public SNS topics (`SnsClient` publishes non-PII IDs/event metadata only).
- Check application logs via `sudo journalctl -u food-delivery-api -n 100 --no-pager` and Nginx logs under `/var/log/nginx/`.
