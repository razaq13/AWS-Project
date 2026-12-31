import api from "./api";

const adminService = {
  getDashboard: () => api.get("/admin/dashboard").then((res) => res.data),
  getSettings: () => api.get("/admin/settings").then((res) => res.data),

  listUsers: (params) => api.get("/admin/users", { params }).then((res) => res.data),
  getUser: (userId) => api.get(`/admin/users/${userId}`).then((res) => res.data),
  updateUserStatus: (userId, payload) =>
    api.patch(`/admin/users/${userId}/status`, payload).then((res) => res.data),

  listRestaurants: (params) =>
    api.get("/admin/restaurants", { params }).then((res) => res.data),
  getRestaurant: (restaurantId) =>
    api.get(`/admin/restaurants/${restaurantId}`).then((res) => res.data),
  updateRestaurantStatus: (restaurantId, payload) =>
    api.patch(`/admin/restaurants/${restaurantId}/status`, payload).then((res) => res.data),

  listDeliveryPartners: (params) =>
    api.get("/admin/delivery-partners", { params }).then((res) => res.data),
  getDeliveryPartner: (partnerId) =>
    api.get(`/admin/delivery-partners/${partnerId}`).then((res) => res.data),
  updateDeliveryPartnerStatus: (partnerId, payload) =>
    api
      .patch(`/admin/delivery-partners/${partnerId}/status`, payload)
      .then((res) => res.data),

  listOrders: (params) =>
    api.get("/admin/orders", { params }).then((res) => res.data),
  getOrder: (orderId) =>
    api.get(`/admin/orders/${orderId}`).then((res) => res.data),

  listAuditLogs: (params) =>
    api.get("/admin/audit-logs", { params }).then((res) => res.data),

  getAnalyticsOverview: (params) =>
    api.get("/admin/analytics/overview", { params }).then((res) => res.data),
  getOrderAnalytics: (params) =>
    api.get("/admin/analytics/orders", { params }).then((res) => res.data),
  getRevenueAnalytics: (params) =>
    api.get("/admin/analytics/revenue", { params }).then((res) => res.data),
  getRestaurantAnalytics: (params) =>
    api.get("/admin/analytics/restaurants", { params }).then((res) => res.data),
  getDeliveryAnalytics: (params) =>
    api.get("/admin/analytics/delivery", { params }).then((res) => res.data),
  getCustomerAnalytics: (params) =>
    api.get("/admin/analytics/customers", { params }).then((res) => res.data),
  exportReportCsv: (params) =>
    api.get("/admin/analytics/export", { params, responseType: "blob" }),
};

export default adminService;
