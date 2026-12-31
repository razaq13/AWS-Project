import { Suspense, lazy } from "react";
import { Route, Routes } from "react-router-dom";
import LoadingSpinner from "../components/LoadingSpinner";
import ProtectedRoute from "./ProtectedRoute";
import UnauthorizedPage from "../pages/auth/UnauthorizedPage";
import { ROLES } from "../utils/constants";

const LandingPage = lazy(() => import("../pages/public/LandingPage"));
const NotFoundPage = lazy(() => import("../pages/public/NotFoundPage"));
const LoginPage = lazy(() => import("../pages/auth/LoginPage"));
const RegisterPage = lazy(() => import("../pages/auth/RegisterPage"));

const CustomerDashboard = lazy(() => import("../pages/customer/CustomerDashboard"));
const BrowseRestaurants = lazy(() => import("../pages/customer/BrowseRestaurants"));
const RestaurantDetails = lazy(() => import("../pages/customer/RestaurantDetails"));
const FoodSearch = lazy(() => import("../pages/customer/FoodSearch"));
const CartCheckout = lazy(() => import("../pages/customer/CartCheckout"));
const CheckoutPage = lazy(() => import("../pages/customer/CheckoutPage"));
const OrderConfirmationPage = lazy(() =>
  import("../pages/customer/OrderConfirmationPage")
);
const CustomerOrders = lazy(() => import("../pages/customer/CustomerOrders"));
const OrderDetailsTracking = lazy(() =>
  import("../pages/customer/OrderDetailsTracking")
);
const CustomerProfile = lazy(() => import("../pages/customer/CustomerProfile"));

const RestaurantDashboard = lazy(() =>
  import("../pages/restaurant/RestaurantDashboard")
);
const MenuManagement = lazy(() => import("../pages/restaurant/MenuManagement"));
const RestaurantOrders = lazy(() => import("../pages/restaurant/RestaurantOrders"));
const RestaurantProfile = lazy(() => import("../pages/restaurant/RestaurantProfile"));

const DeliveryDashboard = lazy(() => import("../pages/delivery/DeliveryDashboard"));
const DeliveryAssignments = lazy(() =>
  import("../pages/delivery/DeliveryAssignments")
);
const DeliveryDetailsPage = lazy(() =>
  import("../pages/delivery/DeliveryDetailsPage")
);
const DeliveryHistory = lazy(() => import("../pages/delivery/DeliveryHistory"));
const DeliveryProfile = lazy(() => import("../pages/delivery/DeliveryProfile"));

const AdminDashboard = lazy(() => import("../pages/admin/AdminDashboard"));
const AdminAnalytics = lazy(() => import("../pages/admin/AdminAnalytics"));
const AdminUsers = lazy(() => import("../pages/admin/AdminUsers"));
const AdminRestaurants = lazy(() => import("../pages/admin/AdminRestaurants"));
const AdminDeliveryPartners = lazy(() =>
  import("../pages/admin/AdminDeliveryPartners")
);
const AdminOrders = lazy(() => import("../pages/admin/AdminOrders"));
const AdminAuditLogs = lazy(() => import("../pages/admin/AdminAuditLogs"));

export default function AppRoutes() {
  return (
    <Suspense fallback={<LoadingSpinner fullScreen label="Loading page..." />}>
      <Routes>
        {/* Public & Auth Routes */}
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/unauthorized" element={<UnauthorizedPage />} />

        {/* Protected Customer Routes */}
        <Route
          path="/customer/dashboard"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CUSTOMER]}>
              <CustomerDashboard />
            </ProtectedRoute>
          }
        />
        <Route
          path="/customer/restaurants"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CUSTOMER]}>
              <BrowseRestaurants />
            </ProtectedRoute>
          }
        />
        <Route
          path="/customer/restaurants/:restaurantId"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CUSTOMER]}>
              <RestaurantDetails />
            </ProtectedRoute>
          }
        />
        <Route
          path="/customer/search"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CUSTOMER]}>
              <FoodSearch />
            </ProtectedRoute>
          }
        />
        <Route
          path="/customer/cart"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CUSTOMER]}>
              <CartCheckout />
            </ProtectedRoute>
          }
        />
        <Route
          path="/customer/checkout"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CUSTOMER]}>
              <CheckoutPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/customer/orders"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CUSTOMER]}>
              <CustomerOrders />
            </ProtectedRoute>
          }
        />
        <Route
          path="/customer/orders/:orderId/confirmation"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CUSTOMER]}>
              <OrderConfirmationPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/customer/orders/:orderId"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CUSTOMER]}>
              <OrderDetailsTracking />
            </ProtectedRoute>
          }
        />
        <Route
          path="/customer/profile"
          element={
            <ProtectedRoute allowedRoles={[ROLES.CUSTOMER]}>
              <CustomerProfile />
            </ProtectedRoute>
          }
        />

        {/* Protected Restaurant Routes */}
        <Route
          path="/restaurant/dashboard"
          element={
            <ProtectedRoute allowedRoles={[ROLES.RESTAURANT]}>
              <RestaurantDashboard />
            </ProtectedRoute>
          }
        />
        <Route
          path="/restaurant/menu"
          element={
            <ProtectedRoute allowedRoles={[ROLES.RESTAURANT]}>
              <MenuManagement />
            </ProtectedRoute>
          }
        />
        <Route
          path="/restaurant/orders"
          element={
            <ProtectedRoute allowedRoles={[ROLES.RESTAURANT]}>
              <RestaurantOrders />
            </ProtectedRoute>
          }
        />
        <Route
          path="/restaurant/profile"
          element={
            <ProtectedRoute allowedRoles={[ROLES.RESTAURANT]}>
              <RestaurantProfile />
            </ProtectedRoute>
          }
        />

        {/* Protected Delivery Partner Routes */}
        <Route
          path="/delivery/dashboard"
          element={
            <ProtectedRoute allowedRoles={[ROLES.DELIVERY_PARTNER]}>
              <DeliveryDashboard />
            </ProtectedRoute>
          }
        />
        <Route
          path="/delivery/assignments"
          element={
            <ProtectedRoute allowedRoles={[ROLES.DELIVERY_PARTNER]}>
              <DeliveryAssignments />
            </ProtectedRoute>
          }
        />
        <Route
          path="/delivery/orders/:orderId"
          element={
            <ProtectedRoute allowedRoles={[ROLES.DELIVERY_PARTNER]}>
              <DeliveryDetailsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/delivery/history"
          element={
            <ProtectedRoute allowedRoles={[ROLES.DELIVERY_PARTNER]}>
              <DeliveryHistory />
            </ProtectedRoute>
          }
        />
        <Route
          path="/delivery/profile"
          element={
            <ProtectedRoute allowedRoles={[ROLES.DELIVERY_PARTNER]}>
              <DeliveryProfile />
            </ProtectedRoute>
          }
        />

        {/* Protected Administrator Routes */}
        <Route
          path="/admin/dashboard"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <AdminDashboard />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/analytics"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <AdminAnalytics />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/users"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <AdminUsers />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/restaurants"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <AdminRestaurants />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/delivery-partners"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <AdminDeliveryPartners />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/orders"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <AdminOrders />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/audit-logs"
          element={
            <ProtectedRoute allowedRoles={[ROLES.ADMIN]}>
              <AdminAuditLogs />
            </ProtectedRoute>
          }
        />

        {/* Fallback */}
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  );
}
