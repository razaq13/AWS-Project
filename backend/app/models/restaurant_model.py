from app.models.dev_store import DEV_STORE


class RestaurantModel:
    """Repository interface for Restaurant records."""

    @staticmethod
    def list_all(cuisine=None, search=None, is_open=None):
        items = list(DEV_STORE["restaurants"].values())
        if cuisine:
            cuisine_lower = cuisine.strip().lower()
            items = [r for r in items if r.get("cuisine", "").lower() == cuisine_lower]
        if is_open is not None:
            items = [r for r in items if bool(r.get("is_open")) is is_open]
        if search:
            q = search.strip().lower()
            items = [
                r
                for r in items
                if q in r.get("restaurant_name", "").lower()
                or q in r.get("description", "").lower()
                or q in r.get("cuisine", "").lower()
            ]
        return items

    @staticmethod
    def list_by_owner_id(owner_id):
        return [
            r for r in DEV_STORE["restaurants"].values() if r.get("owner_id") == owner_id
        ]

    @staticmethod
    def get_by_id(restaurant_id):
        return DEV_STORE["restaurants"].get(restaurant_id)

    @staticmethod
    def create(restaurant_data):
        DEV_STORE["restaurants"][restaurant_data["restaurant_id"]] = restaurant_data
        return restaurant_data

    @staticmethod
    def update(restaurant_id, updates):
        rest = DEV_STORE["restaurants"].get(restaurant_id)
        if not rest:
            return None
        rest.update(updates)
        return rest

    @staticmethod
    def delete(restaurant_id):
        return DEV_STORE["restaurants"].pop(restaurant_id, None)
