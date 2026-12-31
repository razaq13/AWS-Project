import logging
import uuid
from datetime import datetime, timezone
from flask import current_app
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.menu_repository import MenuRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.utils.constants import (
    ROLE_ADMIN,
    ROLE_CUSTOMER,
    ROLE_DELIVERY_PARTNER,
    ROLE_RESTAURANT,
)
from app.utils.exceptions import ConflictError, NotFoundError
from app.utils.validators import ORDER_STATUSES

logger = logging.getLogger(__name__)


def _utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class AdminService:
    """Platform administration, account governance, monitoring, and audit logging."""

    @staticmethod
    def _record_audit(
        admin_user,
        action,
        target_type,
        target_id,
        previous_value,
        new_value,
        reason="",
        result="SUCCESS",
    ):
        entry = {
            "audit_id": f"AUD-{uuid.uuid4().hex[:10].upper()}",
            "admin_id": admin_user["user_id"],
            "admin_email": admin_user.get("email", ""),
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "previous_value": str(previous_value),
            "new_value": str(new_value),
            "reason": (reason or "").strip(),
            "result": result,
            "created_at": _utc_now(),
        }
        AuditLogRepository.record(entry)
        logger.info(
            "Admin audit action=%s target=%s:%s by=%s result=%s",
            action,
            target_type,
            target_id,
            admin_user["user_id"],
            result,
        )
        return entry

    @staticmethod
    def _gather_all_orders(limit_per_status=100):
        orders = []
        seen = set()
        for status in ORDER_STATUSES:
            batch = OrderRepository.list_by_status(status, limit=limit_per_status)["items"]
            for item in batch:
                oid = item["order_id"]
                if oid not in seen:
                    seen.add(oid)
                    orders.append(item)
        orders.sort(key=lambda o: o.get("created_at", ""), reverse=True)
        return orders

    @staticmethod
    def _enrich_orders_for_admin(orders):
        user_cache = {}
        rest_cache = {}
        enriched = []
        for order in orders:
            cust_id = order.get("customer_id")
            if cust_id and cust_id not in user_cache:
                user_cache[cust_id] = UserRepository.get_by_id(cust_id)
            cust = user_cache.get(cust_id) or {}

            rest_id = order.get("restaurant_id")
            if rest_id and rest_id not in rest_cache:
                rest_cache[rest_id] = RestaurantRepository.get_by_id(rest_id)
            rest = rest_cache.get(rest_id) or {}

            partner_id = order.get("delivery_partner_id")
            if partner_id and partner_id not in user_cache:
                user_cache[partner_id] = UserRepository.get_by_id(partner_id)
            partner = user_cache.get(partner_id) or {}

            delivery_status = order.get("delivery_status")
            if not delivery_status:
                if order.get("order_status") in {"PICKED_UP", "IN_TRANSIT", "OUT_FOR_DELIVERY", "DELIVERED"}:
                    delivery_status = order.get("order_status")
                elif partner_id:
                    delivery_status = "ASSIGNED"
                elif order.get("order_status") == "READY_FOR_PICKUP":
                    delivery_status = "AVAILABLE"

            enriched.append(
                {
                    **order,
                    "customer_name": order.get("customer_name") or cust.get("name", "Customer"),
                    "restaurant_name": order.get("restaurant_name") or rest.get("restaurant_name", ""),
                    "delivery_partner_name": order.get("delivery_partner_name") or partner.get("name") or None,
                    "delivery_status": delivery_status,
                }
            )
        return enriched

    @staticmethod
    def get_dashboard():
        customers = UserRepository.list_by_role(ROLE_CUSTOMER, limit=100)["items"]
        restaurants = RestaurantRepository.list_paginated(
            include_suspended=True, limit=100
        )["items"]
        partners = UserRepository.list_by_role(ROLE_DELIVERY_PARTNER, limit=100)["items"]
        all_orders = AdminService._gather_all_orders(limit_per_status=100)

        pending_orders = [
            o
            for o in all_orders
            if o.get("order_status") in {"PENDING", "PLACED", "ACCEPTED", "PREPARING", "READY_FOR_PICKUP"}
        ]
        completed_orders = [
            o for o in all_orders if o.get("order_status") == "DELIVERED"
        ]
        cancelled_orders = [
            o for o in all_orders if o.get("order_status") in {"CANCELLED", "REJECTED"}
        ]
        active_deliveries = [
            o
            for o in all_orders
            if o.get("delivery_partner_id") and o.get("order_status") != "DELIVERED"
        ]

        recent_audits = AuditLogRepository.list_paginated(limit=5)["items"]
        recent_orders = AdminService._enrich_orders_for_admin(all_orders[:5])

        return {
            "stats": {
                "total_customers": len(customers),
                "total_restaurants": len(restaurants),
                "total_delivery_partners": len(partners),
                "total_orders": len(all_orders),
                "pending_orders": len(pending_orders),
                "completed_orders": len(completed_orders),
                "cancelled_orders": len(cancelled_orders),
                "active_deliveries": len(active_deliveries),
            },
            "recent_orders": recent_orders,
            "recent_audits": recent_audits,
        }

    @staticmethod
    def list_users(role=None, search=None, status=None, limit=30, cursor=None):
        if role:
            page = UserRepository.list_by_role(role=role, limit=limit, cursor=cursor)
            items = page["items"]
            next_cursor = page["next_cursor"]
            has_more = page["has_more"]
        else:
            items = []
            for r in (ROLE_CUSTOMER, ROLE_RESTAURANT, ROLE_DELIVERY_PARTNER, ROLE_ADMIN):
                items.extend(UserRepository.list_by_role(role=r, limit=100)["items"])
            items.sort(key=lambda u: u.get("created_at", ""), reverse=True)
            next_cursor = None
            has_more = False

        if status:
            target = status.strip().upper()
            items = [u for u in items if u.get("account_status", "ACTIVE").upper() == target]

        if search:
            q = search.strip().lower()
            items = [
                u
                for u in items
                if q in str(u.get("name", "")).lower()
                or q in str(u.get("email", "")).lower()
                or q in str(u.get("user_id", "")).lower()
            ]

        return {
            "items": items[:limit] if not role else items,
            "next_cursor": next_cursor,
            "has_more": has_more,
        }

    @staticmethod
    def get_user(user_id):
        user = UserRepository.get_by_id(user_id)
        if not user:
            raise NotFoundError(f"User '{user_id}' not found.")
        return UserRepository.sanitize(user)

    @staticmethod
    def update_user_status(admin_user, target_user_id, new_status, reason=""):
        target = UserRepository.get_by_id(target_user_id)
        if not target:
            raise NotFoundError(f"User '{target_user_id}' not found.")

        prev_status = target.get("account_status", "ACTIVE")
        if target_user_id == admin_user["user_id"] and new_status != "ACTIVE":
            AdminService._record_audit(
                admin_user=admin_user,
                action="USER_STATUS_UPDATE_BLOCKED",
                target_type="USER",
                target_id=target_user_id,
                previous_value=prev_status,
                new_value=new_status,
                reason=reason or "Self-deactivation attempted",
                result="FAILED",
            )
            raise ConflictError("Administrators cannot deactivate their own active account.")

        updated = UserRepository.update(
            target_user_id,
            {"account_status": new_status, "updated_at": _utc_now()},
        )
        AdminService._record_audit(
            admin_user=admin_user,
            action="USER_STATUS_UPDATED",
            target_type="USER",
            target_id=target_user_id,
            previous_value=prev_status,
            new_value=new_status,
            reason=reason,
            result="SUCCESS",
        )
        return UserRepository.sanitize(updated)

    @staticmethod
    def list_restaurants(search=None, status=None, limit=30, cursor=None):
        page = RestaurantRepository.list_paginated(
            search=search,
            include_suspended=True,
            limit=limit,
            cursor=cursor,
        )
        owner_cache = {}
        enriched = []
        for rest in page["items"]:
            acct_status = rest.get("account_status", "ACTIVE")
            if status and acct_status.upper() != status.strip().upper():
                continue
            oid = rest.get("owner_id")
            if oid and oid not in owner_cache:
                owner_cache[oid] = UserRepository.sanitize(UserRepository.get_by_id(oid))
            owner = owner_cache.get(oid) or {}
            enriched.append(
                {
                    **rest,
                    "account_status": acct_status,
                    "owner_name": owner.get("name", ""),
                    "owner_email": owner.get("email", ""),
                }
            )
        return {
            "items": enriched,
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        }

    @staticmethod
    def get_restaurant(restaurant_id):
        rest = RestaurantRepository.get_by_id(restaurant_id)
        if not rest:
            raise NotFoundError(f"Restaurant '{restaurant_id}' not found.")
        owner = UserRepository.sanitize(UserRepository.get_by_id(rest.get("owner_id"))) or {}
        menus = MenuRepository.list_by_restaurant(restaurant_id, limit=100)["items"]
        orders = OrderRepository.list_by_restaurant(restaurant_id, limit=100)["items"]
        return {
            **rest,
            "account_status": rest.get("account_status", "ACTIVE"),
            "owner_name": owner.get("name", ""),
            "owner_email": owner.get("email", ""),
            "menu_count": len(menus),
            "order_count": len(orders),
        }

    @staticmethod
    def update_restaurant_status(admin_user, restaurant_id, new_status, reason=""):
        rest = RestaurantRepository.get_by_id(restaurant_id)
        if not rest:
            raise NotFoundError(f"Restaurant '{restaurant_id}' not found.")
        prev_status = rest.get("account_status", "ACTIVE")
        updates = {
            "account_status": new_status,
            "updated_at": _utc_now(),
        }
        if new_status == "SUSPENDED":
            updates["is_open"] = False
        updated = RestaurantRepository.update(restaurant_id, updates)
        AdminService._record_audit(
            admin_user=admin_user,
            action="RESTAURANT_STATUS_UPDATED",
            target_type="RESTAURANT",
            target_id=restaurant_id,
            previous_value=prev_status,
            new_value=new_status,
            reason=reason,
            result="SUCCESS",
        )
        return updated

    @staticmethod
    def list_delivery_partners(search=None, status=None, limit=30, cursor=None):
        page = UserRepository.list_by_role(
            ROLE_DELIVERY_PARTNER, limit=limit, cursor=cursor
        )
        enriched = []
        for partner in page["items"]:
            acct_status = partner.get("account_status", "ACTIVE")
            if status and acct_status.upper() != status.strip().upper():
                continue
            if search:
                q = search.strip().lower()
                if (
                    q not in str(partner.get("name", "")).lower()
                    and q not in str(partner.get("email", "")).lower()
                    and q not in str(partner.get("user_id", "")).lower()
                ):
                    continue
            deliveries = DeliveryRepository.list_by_partner(
                partner["user_id"], limit=100
            )["items"]
            active_count = sum(
                1 for d in deliveries if d.get("delivery_status") != "DELIVERED"
            )
            completed_count = sum(
                1 for d in deliveries if d.get("delivery_status") == "DELIVERED"
            )
            enriched.append(
                {
                    **partner,
                    "active_deliveries": active_count,
                    "completed_deliveries": completed_count,
                    "total_deliveries": len(deliveries),
                }
            )
        return {
            "items": enriched,
            "next_cursor": page["next_cursor"],
            "has_more": page["has_more"],
        }

    @staticmethod
    def get_delivery_partner(partner_id):
        partner = UserRepository.get_by_id(partner_id)
        if not partner or partner.get("role") != ROLE_DELIVERY_PARTNER:
            raise NotFoundError(f"Delivery partner '{partner_id}' not found.")
        deliveries = DeliveryRepository.list_by_partner(partner_id, limit=50)["items"]
        return {
            "partner": UserRepository.sanitize(partner),
            "deliveries": deliveries,
            "stats": {
                "active_deliveries": sum(
                    1 for d in deliveries if d.get("delivery_status") != "DELIVERED"
                ),
                "completed_deliveries": sum(
                    1 for d in deliveries if d.get("delivery_status") == "DELIVERED"
                ),
                "total_deliveries": len(deliveries),
            },
        }

    @staticmethod
    def update_delivery_partner_status(admin_user, partner_id, new_status, reason=""):
        partner = UserRepository.get_by_id(partner_id)
        if not partner or partner.get("role") != ROLE_DELIVERY_PARTNER:
            raise NotFoundError(f"Delivery partner '{partner_id}' not found.")
        prev_status = partner.get("account_status", "ACTIVE")
        updated = UserRepository.update(
            partner_id,
            {"account_status": new_status, "updated_at": _utc_now()},
        )
        AdminService._record_audit(
            admin_user=admin_user,
            action="DELIVERY_PARTNER_STATUS_UPDATED",
            target_type="DELIVERY_PARTNER",
            target_id=partner_id,
            previous_value=prev_status,
            new_value=new_status,
            reason=reason,
            result="SUCCESS",
        )
        return UserRepository.sanitize(updated)

    @staticmethod
    def list_orders(
        status=None, restaurant_id=None, customer_id=None, search=None, limit=30, cursor=None
    ):
        next_cursor = None
        has_more = False
        if restaurant_id:
            page = OrderRepository.list_by_restaurant(
                restaurant_id=restaurant_id.strip(),
                status=status,
                limit=limit,
                cursor=cursor,
            )
            items = page["items"]
            next_cursor = page["next_cursor"]
            has_more = page["has_more"]
        elif customer_id:
            page = OrderRepository.list_by_customer(
                customer_id=customer_id.strip(),
                status=status,
                limit=limit,
                cursor=cursor,
            )
            items = page["items"]
            next_cursor = page["next_cursor"]
            has_more = page["has_more"]
        elif status:
            page = OrderRepository.list_by_status(
                status=status.strip().upper(),
                limit=limit,
                cursor=cursor,
            )
            items = page["items"]
            next_cursor = page["next_cursor"]
            has_more = page["has_more"]
        else:
            items = AdminService._gather_all_orders(limit_per_status=max(limit, 50))[:limit]

        enriched = AdminService._enrich_orders_for_admin(items)
        if search:
            q = search.strip().lower()
            enriched = [
                o
                for o in enriched
                if q in str(o.get("order_id", "")).lower()
                or q in str(o.get("restaurant_name", "")).lower()
                or q in str(o.get("customer_name", "")).lower()
            ]
        return {
            "items": enriched,
            "next_cursor": next_cursor,
            "has_more": has_more,
        }

    @staticmethod
    def get_order(order_id):
        order = OrderRepository.get_by_id(order_id)
        if not order:
            raise NotFoundError(f"Order '{order_id}' not found.")
        enriched = AdminService._enrich_orders_for_admin([order])[0]
        delivery = DeliveryRepository.get_by_order_id(order_id)
        return {
            **enriched,
            "delivery_record": delivery,
        }

    @staticmethod
    def list_audit_logs(admin_id=None, action=None, search=None, limit=30, cursor=None):
        return AuditLogRepository.list_paginated(
            admin_id=admin_id,
            action=action,
            search=search,
            limit=limit,
            cursor=cursor,
        )

    @staticmethod
    def get_platform_settings():
        return {
            "environment": current_app.config.get("ENV_NAME", "development"),
            "aws_region": current_app.config.get("AWS_REGION", "ap-south-1"),
            "default_delivery_fee": float(current_app.config.get("DEFAULT_DELIVERY_FEE", 35.0)),
            "default_tax_rate": float(current_app.config.get("DEFAULT_TAX_RATE", 0.0)),
            "sns_enabled": bool(current_app.config.get("SNS_ENABLED", False)),
            "jwt_access_minutes": int(current_app.config["JWT_ACCESS_TOKEN_EXPIRES"].total_seconds() // 60),
            "jwt_cookie_secure": bool(current_app.config.get("JWT_COOKIE_SECURE", False)),
        }
