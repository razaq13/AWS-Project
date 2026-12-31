from app.models.dev_store import DEV_STORE


class OrderModel:
    """Repository interface for Order records."""

    @staticmethod
    def list_all(customer_id=None, restaurant_id=None, status=None):
        items = list(DEV_STORE["orders"].values())
        if customer_id:
            items = [o for o in items if o.get("customer_id") == customer_id]
        if restaurant_id:
            items = [o for o in items if o.get("restaurant_id") == restaurant_id]
        if status:
            status_upper = status.strip().upper()
            items = [o for o in items if o.get("order_status") == status_upper]
        return sorted(items, key=lambda o: o.get("created_at", ""), reverse=True)

    @staticmethod
    def get_by_id(order_id):
        return DEV_STORE["orders"].get(order_id)

    @staticmethod
    def create(order_data):
        DEV_STORE["orders"][order_data["order_id"]] = order_data
        return order_data

    @staticmethod
    def update(order_id, updates):
        order = DEV_STORE["orders"].get(order_id)
        if not order:
            return None
        order.update(updates)
        return order
