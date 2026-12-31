import api from "./api";

const notificationService = {
  listNotifications: (params) =>
    api.get("/notifications", { params }).then((res) => res.data),
  getUnreadCount: () =>
    api.get("/notifications/unread-count").then((res) => res.data),
  markAsRead: (notificationId) =>
    api.patch(`/notifications/${notificationId}/read`).then((res) => res.data),
  markAllAsRead: () =>
    api.patch("/notifications/read-all").then((res) => res.data),
  getPreferences: () =>
    api.get("/notifications/preferences").then((res) => res.data),
  updatePreferences: (payload) =>
    api.put("/notifications/preferences", payload).then((res) => res.data),
  sendTestNotification: (payload) =>
    api.post("/notifications/test", payload).then((res) => res.data),
};

export default notificationService;
