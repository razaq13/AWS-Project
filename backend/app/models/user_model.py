from app.models.dev_store import DEV_STORE


class UserModel:
    """Repository interface for User records (in-memory in Phase 4-5, DynamoDB in Phase 6)."""

    @staticmethod
    def sanitize(user):
        if not user:
            return None
        return {k: v for k, v in user.items() if k != "password_hash"}

    @staticmethod
    def list_all(role=None):
        users = list(DEV_STORE["users"].values())
        if role:
            role_upper = role.strip().upper()
            users = [u for u in users if u.get("role", "").upper() == role_upper]
        return [UserModel.sanitize(u) for u in users]

    @staticmethod
    def get_by_id(user_id):
        return DEV_STORE["users"].get(user_id)

    @staticmethod
    def get_by_email(email):
        normalized = (email or "").strip().lower()
        for user in DEV_STORE["users"].values():
            if user.get("email", "").lower() == normalized:
                return user
        return None

    @staticmethod
    def create(user_data):
        DEV_STORE["users"][user_data["user_id"]] = user_data
        return user_data

    @staticmethod
    def update(user_id, updates):
        user = DEV_STORE["users"].get(user_id)
        if not user:
            return None
        user.update(updates)
        return user
