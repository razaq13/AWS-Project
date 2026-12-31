export const ROLES = {
  CUSTOMER: "CUSTOMER",
  RESTAURANT: "RESTAURANT",
  DELIVERY_PARTNER: "DELIVERY_PARTNER",
  ADMIN: "ADMIN",
};

export const ROLE_LABELS = {
  [ROLES.CUSTOMER]: "Customer",
  [ROLES.RESTAURANT]: "Restaurant",
  [ROLES.DELIVERY_PARTNER]: "Delivery Partner",
  [ROLES.ADMIN]: "Administrator",
};

export const ROLE_HOME_ROUTES = {
  [ROLES.CUSTOMER]: "/customer/dashboard",
  [ROLES.RESTAURANT]: "/restaurant/dashboard",
  [ROLES.DELIVERY_PARTNER]: "/delivery/dashboard",
  [ROLES.ADMIN]: "/admin/dashboard",
};

export const FOOD_CATEGORY_LIST = [
  "Biryani",
  "Pizza",
  "Burgers",
  "North Indian",
  "South Indian",
  "Asian",
  "Fast Food",
  "Starters",
  "Main Course",
  "Desserts",
  "Beverages",
  "Other",
];

export const FOOD_FILTER_CATEGORIES = ["All", ...FOOD_CATEGORY_LIST];

export const AVAILABILITY_STATUS = {
  AVAILABLE: "AVAILABLE",
  UNAVAILABLE: "UNAVAILABLE",
  OUT_OF_STOCK: "OUT_OF_STOCK",
};

export const AVAILABILITY_OPTIONS = [
  { value: "AVAILABLE", label: "Available" },
  { value: "UNAVAILABLE", label: "Unavailable" },
  { value: "OUT_OF_STOCK", label: "Out of Stock" },
];

export const ORDER_STATUS = {
  PENDING: "PENDING",
  PLACED: "PLACED",
  ACCEPTED: "ACCEPTED",
  PREPARING: "PREPARING",
  READY_FOR_PICKUP: "READY_FOR_PICKUP",
  ASSIGNED: "ASSIGNED",
  PICKED_UP: "PICKED_UP",
  IN_TRANSIT: "IN_TRANSIT",
  OUT_FOR_DELIVERY: "OUT_FOR_DELIVERY",
  DELIVERED: "DELIVERED",
  REJECTED: "REJECTED",
  CANCELLED: "CANCELLED",
};

export const DELIVERY_STATUS = {
  AVAILABLE: "AVAILABLE",
  ASSIGNED: "ASSIGNED",
  PICKED_UP: "PICKED_UP",
  IN_TRANSIT: "IN_TRANSIT",
  OUT_FOR_DELIVERY: "OUT_FOR_DELIVERY",
  DELIVERED: "DELIVERED",
};

export const TRACKING_STEPS = [
  { key: ORDER_STATUS.PLACED, label: "Order Placed", description: "Order sent to restaurant" },
  { key: ORDER_STATUS.ACCEPTED, label: "Restaurant Accepted", description: "Kitchen confirmed your order" },
  { key: ORDER_STATUS.PREPARING, label: "Food Preparation", description: "Chef is preparing your meal" },
  { key: ORDER_STATUS.READY_FOR_PICKUP, label: "Ready for Pickup", description: "Packed and awaiting courier" },
  { key: ORDER_STATUS.PICKED_UP, label: "Picked Up", description: "Courier collected your order" },
  { key: ORDER_STATUS.OUT_FOR_DELIVERY, label: "Out for Delivery", description: "On the way to your address" },
  { key: ORDER_STATUS.DELIVERED, label: "Delivered", description: "Enjoy your meal!" },
];

export const PAYMENT_METHODS = [
  {
    id: "UPI",
    label: "UPI (PhonePe / GPay / Paytm / BHIM)",
    hint: "Enter your UPI ID to receive an instant collect payment request on your app",
  },
  {
    id: "CARD",
    label: "Credit / Debit Card & NetBanking",
    hint: "Secure checkout powered by Razorpay (verified server-side)",
  },
  {
    id: "COD",
    label: "Cash on Delivery",
    hint: "Pay in cash or UPI QR when your order arrives",
  },
];
