from app.models.dev_store import DEV_STORE


class DeliveryModel:
    """Repository interface for Delivery assignment records."""

    @staticmethod
    def list_all(delivery_partner_id=None, delivery_status=None, order_id=None):
        items = list(DEV_STORE["deliveries"].values())
        if delivery_partner_id:
            items = [d for d in items if d.get("delivery_partner_id") == delivery_partner_id]
        if delivery_status:
            status_upper = delivery_status.strip().upper()
            items = [d for d in items if d.get("delivery_status") == status_upper]
        if order_id:
            items = [d for d in items if d.get("order_id") == order_id]
        return sorted(items, key=lambda d: d.get("assigned_at", ""), reverse=True)

    @staticmethod
    def get_by_id(delivery_id):
        return DEV_STORE["deliveries"].get(delivery_id)

    @staticmethod
    def get_by_order_id(order_id):
        for delivery in DEV_STORE["deliveries"].values():
            if delivery.get("order_id") == order_id:
                return delivery
        return None

    @staticmethod
    def create(delivery_data):
        DEV_STORE["deliveries"][delivery_data["delivery_id"]] = delivery_data
        return delivery_data

    @staticmethod
    def update(delivery_id, updates):
        delivery = DEV_STORE["deliveries"].get(delivery_id)
        if not delivery:
            return None
        delivery.update(updates)
        return delivery
