import api from "./api";

const authService = {
  registerCustomer: (payload) =>
    api.post("/auth/register/customer", payload).then((res) => res.data),
  registerRestaurant: (payload) =>
    api.post("/auth/register/restaurant", payload).then((res) => res.data),
  registerDelivery: (payload) =>
    api.post("/auth/register/delivery", payload).then((res) => res.data),
  login: (payload) => api.post("/auth/login", payload).then((res) => res.data),
  refresh: () => api.post("/auth/refresh").then((res) => res.data),
  logout: () => api.post("/auth/logout").then((res) => res.data),
  getMe: () => api.get("/auth/me").then((res) => res.data),
};

export default authService;
