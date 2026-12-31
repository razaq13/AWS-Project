import api from "./api";

const deliveryService = {
  getDashboard: () => api.get("/delivery/dashboard").then((res) => res.data),
  listAvailable: (params) =>
    api.get("/delivery/available", { params }).then((res) => res.data),
  acceptDelivery: (orderId) =>
    api.post(`/delivery/${orderId}/accept`).then((res) => res.data),
  listMyDeliveries: (params) =>
    api.get("/delivery/my-deliveries", { params }).then((res) => res.data),
  getDeliveryDetails: (orderId) =>
    api.get(`/delivery/${orderId}`).then((res) => res.data),
  updateDeliveryStatus: (orderId, status) =>
    api.patch(`/delivery/${orderId}/status`, { status }).then((res) => res.data),

  // Legacy /api/deliveries helpers
  listDeliveries: (params) =>
    api.get("/deliveries", { params }).then((res) => res.data),
  assignDelivery: (payload) =>
    api.post("/deliveries/assign", payload).then((res) => res.data),
  updateStatus: (deliveryId, status) =>
    api.put(`/deliveries/${deliveryId}/status`, { status }).then((res) => res.data),
};

export default deliveryService;
