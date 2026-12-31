from app.models.dev_store import DEV_STORE


class MenuModel:
    """Repository interface for Menu items."""

    @staticmethod
    def list_by_restaurant(restaurant_id, category=None, search=None, available_only=False):
        items = [
            m for m in DEV_STORE["menus"].values() if m.get("restaurant_id") == restaurant_id
        ]
        if category:
            cat_lower = category.strip().lower()
            items = [m for m in items if m.get("category", "").lower() == cat_lower]
        if available_only:
            items = [m for m in items if m.get("availability") is True]
        if search:
            q = search.strip().lower()
            items = [
                m
                for m in items
                if q in m.get("food_name", "").lower()
                or q in m.get("description", "").lower()
            ]
        return items

    @staticmethod
    def get_by_id(menu_id):
        return DEV_STORE["menus"].get(menu_id)

    @staticmethod
    def create(menu_data):
        DEV_STORE["menus"][menu_data["menu_id"]] = menu_data
        return menu_data

    @staticmethod
    def update(menu_id, updates):
        item = DEV_STORE["menus"].get(menu_id)
        if not item:
            return None
        item.update(updates)
        return item

    @staticmethod
    def delete(menu_id):
        return DEV_STORE["menus"].pop(menu_id, None)
