import api from "./api";

const restaurantService = {
  // Public / Customer endpoints
  listRestaurants: (params) =>
    api.get("/restaurants", { params }).then((res) => res.data),
  getRestaurant: (restaurantId) =>
    api.get(`/restaurants/${restaurantId}`).then((res) => res.data),
  getMenu: (restaurantId, params) =>
    api.get(`/restaurants/${restaurantId}/menu`, { params }).then((res) => res.data),
  getMenuItem: (menuId) =>
    api.get(`/menu/${menuId}`).then((res) => res.data),

  // Restaurant Owner management endpoints
  getOwnerDashboard: () =>
    api.get("/restaurant/dashboard").then((res) => res.data),
  getOwnerOrders: (params) =>
    api.get("/restaurant/orders", { params }).then((res) => res.data),
  getOwnerMenu: (params) =>
    api.get("/restaurant/menu", { params }).then((res) => res.data),
  createRestaurant: (payload) =>
    api.post("/restaurants", payload).then((res) => res.data),
  updateRestaurant: (restaurantId, payload) =>
    api.put(`/restaurants/${restaurantId}`, payload).then((res) => res.data),
  updateRestaurantStatus: (restaurantId, isOpen) =>
    api
      .patch(`/restaurants/${restaurantId}/status`, { is_open: isOpen })
      .then((res) => res.data),
  addMenuItem: (restaurantId, payload) =>
    api.post(`/restaurants/${restaurantId}/menu`, payload).then((res) => res.data),
  updateMenuItem: (menuId, payload) =>
    api.put(`/menu/${menuId}`, payload).then((res) => res.data),
  updateMenuAvailability: (menuId, payload) =>
    api.patch(`/menu/${menuId}/availability`, payload).then((res) => res.data),
  deleteMenuItem: (menuId) =>
    api.delete(`/menu/${menuId}`).then((res) => res.data),
};

export default restaurantService;
