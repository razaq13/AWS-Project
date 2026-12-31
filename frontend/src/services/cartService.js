import api from "./api";

const cartService = {
  getCart: () => api.get("/cart").then((res) => res.data),
  addItem: (payload) => api.post("/cart/items", payload).then((res) => res.data),
  updateItem: (itemId, quantity) =>
    api.put(`/cart/items/${itemId}`, { quantity }).then((res) => res.data),
  removeItem: (itemId) =>
    api.delete(`/cart/items/${itemId}`).then((res) => res.data),
  clearCart: () => api.delete("/cart").then((res) => res.data),
};

export default cartService;
