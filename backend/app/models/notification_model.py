_IN_MEMORY_NOTIFICATIONS = []


class NotificationModel:
    """Development placeholder for in-app notifications (AWS SNS integration in Phase 10)."""

    @staticmethod
    def list_all(user_id=None):
        items = list(_IN_MEMORY_NOTIFICATIONS)
        if user_id:
            items = [n for n in items if n.get("user_id") == user_id]
        return sorted(items, key=lambda n: n.get("created_at", ""), reverse=True)

    @staticmethod
    def create(notification_data):
        _IN_MEMORY_NOTIFICATIONS.append(notification_data)
        return notification_data

    @staticmethod
    def clear():
        _IN_MEMORY_NOTIFICATIONS.clear()
