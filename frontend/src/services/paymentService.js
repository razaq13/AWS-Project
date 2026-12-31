import api from "./api";

const paymentService = {
  getConfig: () => api.get("/payments/config").then((res) => res.data),
  initiateUpiCollect: (orderId, upiId) =>
    api
      .post("/payments/upi/collect", { order_id: orderId, upi_id: upiId })
      .then((res) => res.data),
  initiateCardPayment: (orderId) =>
    api
      .post("/payments/card/initiate", { order_id: orderId })
      .then((res) => res.data),
  verifyPayment: (payload) =>
    api.post("/payments/verify", payload).then((res) => res.data),
  getPaymentStatus: (orderId) =>
    api.get(`/payments/orders/${orderId}/status`).then((res) => res.data),
};

export default paymentService;
