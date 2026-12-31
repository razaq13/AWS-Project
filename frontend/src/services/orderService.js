import api from "./api";

const orderService = {
  previewCheckout: (payload = {}) =>
    api.post("/checkout/preview", payload).then((res) => res.data),
  placeOrder: (payload, idempotencyKey = null) =>
    api
      .post("/orders", payload, {
        headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
      })
      .then((res) => res.data),
  listOrders: (params) => api.get("/orders", { params }).then((res) => res.data),
  getMyOrders: (params) =>
    api.get("/orders/my-orders", { params }).then((res) => res.data),
  getOrder: (orderId) => api.get(`/orders/${orderId}`).then((res) => res.data),
  updateOrderStatus: (orderId, status, reason = "") =>
    api.put(`/orders/${orderId}/status`, { status, reason }).then((res) => res.data),
};

export default orderService;
