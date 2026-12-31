import api from "./api";

const userService = {
  listUsers: (params) => api.get("/users", { params }).then((res) => res.data),
  getProfile: (userId) =>
    api.get("/users/profile", { params: userId ? { user_id: userId } : {} }).then((res) => res.data),
  updateProfile: (payload, userId) =>
    api.put("/users/profile", payload, { params: userId ? { user_id: userId } : {} }).then((res) => res.data),
};

export default userService;
