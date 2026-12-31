import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import cartService from "../services/cartService";
import { useAuthContext } from "./AuthContext";
import { ROLES } from "../utils/constants";

const CartContext = createContext(null);
const GUEST_STORAGE_KEY = "nextgen_food_guest_cart";
const ESTIMATED_DELIVERY_FEE = 35;

const EMPTY_CART = {
  restaurant_id: null,
  restaurant_name: "",
  restaurant_address: "",
  items: [],
  item_count: 0,
  subtotal: 0,
};

const normalizeBackendCart = (backendCart) => {
  if (!backendCart || !Array.isArray(backendCart.items) || backendCart.items.length === 0) {
    return { ...EMPTY_CART };
  }
  return {
    restaurant_id: backendCart.restaurant_id || null,
    restaurant_name: backendCart.restaurant?.restaurant_name || "",
    restaurant_address: backendCart.restaurant?.address || "",
    items: backendCart.items.map((item) => ({
      menu_id: item.menu_id,
      restaurant_id: item.restaurant_id,
      food_name: item.food_name,
      category: item.category || "",
      price: Number(item.unit_price ?? item.price ?? 0),
      unit_price: Number(item.unit_price ?? item.price ?? 0),
      subtotal: Number(item.subtotal ?? 0),
      image_url: item.image_url || "",
      quantity: Number(item.quantity ?? 1),
      availability: Boolean(item.availability ?? true),
      availability_status: item.availability_status || "AVAILABLE",
    })),
    item_count: Number(backendCart.item_count ?? 0),
    subtotal: Number(backendCart.subtotal ?? 0),
    updated_at: backendCart.updated_at || null,
  };
};

export function CartProvider({ children }) {
  const { user, isAuthenticated, isLoading: authLoading } = useAuthContext();
  const isCustomer = isAuthenticated && user?.role === ROLES.CUSTOMER;

  const [cart, setCart] = useState({ ...EMPTY_CART });
  const [loading, setLoading] = useState(false);
  const [updatingItemId, setUpdatingItemId] = useState(null);
  const inFlightRef = useRef(false);

  const loadGuestCart = useCallback(() => {
    try {
      const saved = sessionStorage.getItem(GUEST_STORAGE_KEY);
      return saved ? JSON.parse(saved) : { ...EMPTY_CART };
    } catch {
      return { ...EMPTY_CART };
    }
  }, []);

  const persistGuestCart = useCallback((nextCart) => {
    try {
      sessionStorage.setItem(GUEST_STORAGE_KEY, JSON.stringify(nextCart));
    } catch {
      // ignore storage failure
    }
  }, []);

  const refreshCart = useCallback(async () => {
    if (!isCustomer) {
      if (!isAuthenticated) {
        setCart(loadGuestCart());
      } else {
        setCart({ ...EMPTY_CART });
      }
      return { ...EMPTY_CART };
    }

    setLoading(true);
    try {
      const res = await cartService.getCart();
      const normalized = normalizeBackendCart(res.data?.cart);
      setCart(normalized);
      return normalized;
    } catch {
      return cart;
    } finally {
      setLoading(false);
    }
  }, [isCustomer, isAuthenticated, loadGuestCart]);

  useEffect(() => {
    if (authLoading) return;
    if (isCustomer) {
      sessionStorage.removeItem(GUEST_STORAGE_KEY);
      refreshCart();
    } else if (!isAuthenticated) {
      setCart(loadGuestCart());
    } else {
      setCart({ ...EMPTY_CART });
    }
  }, [authLoading, isCustomer, isAuthenticated, user?.user_id, refreshCart, loadGuestCart]);

  const addItem = useCallback(
    async (item, restaurant, quantity = 1) => {
      if (isAuthenticated && !isCustomer) {
        return {
          conflict: false,
          error: "Only customer accounts can add items to a cart.",
        };
      }

      if (isCustomer) {
        if (inFlightRef.current) {
          return { conflict: false, error: "Please wait for the previous cart update." };
        }
        inFlightRef.current = true;
        setUpdatingItemId(item.menu_id);
        try {
          const res = await cartService.addItem({
            restaurant_id: restaurant?.restaurant_id || item.restaurant_id,
            menu_id: item.menu_id,
            quantity,
          });
          const normalized = normalizeBackendCart(res.data?.cart);
          setCart(normalized);
          return { conflict: false, cart: normalized };
        } catch (err) {
          const msg = err?.message || "Could not add item to cart";
          if (err?.status === 409 && msg.toLowerCase().includes("another restaurant")) {
            return {
              conflict: true,
              currentRestaurantName: cart.restaurant_name || "another restaurant",
            };
          }
          return { conflict: false, error: msg };
        } finally {
          setUpdatingItemId(null);
          inFlightRef.current = false;
        }
      }

      // Guest preview cart prior to sign-in
      if (
        cart.restaurant_id &&
        restaurant?.restaurant_id &&
        cart.restaurant_id !== restaurant.restaurant_id &&
        cart.items.length > 0
      ) {
        return { conflict: true, currentRestaurantName: cart.restaurant_name };
      }

      const existing = cart.items.find((entry) => entry.menu_id === item.menu_id);
      const nextItems = existing
        ? cart.items.map((entry) =>
            entry.menu_id === item.menu_id
              ? { ...entry, quantity: entry.quantity + quantity }
              : entry
          )
        : [
            ...cart.items,
            {
              menu_id: item.menu_id,
              restaurant_id: restaurant.restaurant_id,
              food_name: item.food_name,
              price: Number(item.price),
              unit_price: Number(item.price),
              image_url: item.image_url,
              quantity,
            },
          ];

      const nextCart = {
        ...cart,
        restaurant_id: restaurant.restaurant_id,
        restaurant_name: restaurant.restaurant_name,
        items: nextItems,
      };
      setCart(nextCart);
      persistGuestCart(nextCart);
      return { conflict: false, cart: nextCart };
    },
    [isAuthenticated, isCustomer, cart, persistGuestCart]
  );

  const replaceCartAndAdd = useCallback(
    async (item, restaurant, quantity = 1) => {
      if (isCustomer) {
        setUpdatingItemId(item.menu_id);
        try {
          await cartService.clearCart();
          const res = await cartService.addItem({
            restaurant_id: restaurant?.restaurant_id || item.restaurant_id,
            menu_id: item.menu_id,
            quantity,
          });
          const normalized = normalizeBackendCart(res.data?.cart);
          setCart(normalized);
          return { error: null, cart: normalized };
        } catch (err) {
          return { error: err?.message || "Failed to replace cart" };
        } finally {
          setUpdatingItemId(null);
        }
      }

      const nextCart = {
        restaurant_id: restaurant.restaurant_id,
        restaurant_name: restaurant.restaurant_name,
        items: [
          {
            menu_id: item.menu_id,
            restaurant_id: restaurant.restaurant_id,
            food_name: item.food_name,
            price: Number(item.price),
            unit_price: Number(item.price),
            image_url: item.image_url,
            quantity,
          },
        ],
      };
      setCart(nextCart);
      persistGuestCart(nextCart);
      return { error: null, cart: nextCart };
    },
    [isCustomer, persistGuestCart]
  );

  const updateQuantity = useCallback(
    async (menuId, delta) => {
      const target = cart.items.find((entry) => entry.menu_id === menuId);
      if (!target) return { error: "Item not found in cart" };
      const nextQuantity = target.quantity + delta;

      if (isCustomer) {
        setUpdatingItemId(menuId);
        try {
          const res =
            nextQuantity <= 0
              ? await cartService.removeItem(menuId)
              : await cartService.updateItem(menuId, nextQuantity);
          const normalized = normalizeBackendCart(res.data?.cart);
          setCart(normalized);
          return { error: null, cart: normalized };
        } catch (err) {
          return { error: err?.message || "Failed to update quantity" };
        } finally {
          setUpdatingItemId(null);
        }
      }

      const updatedItems = cart.items
        .map((entry) =>
          entry.menu_id === menuId ? { ...entry, quantity: nextQuantity } : entry
        )
        .filter((entry) => entry.quantity > 0);
      const nextCart =
        updatedItems.length === 0
          ? { ...EMPTY_CART }
          : { ...cart, items: updatedItems };
      setCart(nextCart);
      persistGuestCart(nextCart);
      return { error: null, cart: nextCart };
    },
    [cart, isCustomer, persistGuestCart]
  );

  const removeItem = useCallback(
    async (menuId) => {
      if (isCustomer) {
        setUpdatingItemId(menuId);
        try {
          const res = await cartService.removeItem(menuId);
          const normalized = normalizeBackendCart(res.data?.cart);
          setCart(normalized);
          return { error: null, cart: normalized };
        } catch (err) {
          return { error: err?.message || "Failed to remove item" };
        } finally {
          setUpdatingItemId(null);
        }
      }

      const updatedItems = cart.items.filter((entry) => entry.menu_id !== menuId);
      const nextCart =
        updatedItems.length === 0
          ? { ...EMPTY_CART }
          : { ...cart, items: updatedItems };
      setCart(nextCart);
      persistGuestCart(nextCart);
      return { error: null, cart: nextCart };
    },
    [cart, isCustomer, persistGuestCart]
  );

  const clearCart = useCallback(async () => {
    if (isCustomer) {
      setLoading(true);
      try {
        await cartService.clearCart();
        setCart({ ...EMPTY_CART });
        return { error: null };
      } catch (err) {
        return { error: err?.message || "Failed to clear cart" };
      } finally {
        setLoading(false);
      }
    }

    setCart({ ...EMPTY_CART });
    persistGuestCart({ ...EMPTY_CART });
    return { error: null };
  }, [isCustomer, persistGuestCart]);

  const resetLocalCart = useCallback(() => {
    setCart({ ...EMPTY_CART });
    sessionStorage.removeItem(GUEST_STORAGE_KEY);
  }, []);

  const totals = useMemo(() => {
    const subtotal =
      cart.subtotal && isCustomer
        ? Number(cart.subtotal)
        : cart.items.reduce(
            (sum, item) => sum + Number(item.price) * Number(item.quantity),
            0
          );
    const deliveryFee = cart.items.length > 0 ? ESTIMATED_DELIVERY_FEE : 0;
    const total = subtotal + deliveryFee;
    const itemCount =
      cart.item_count && isCustomer
        ? Number(cart.item_count)
        : cart.items.reduce((sum, item) => sum + Number(item.quantity), 0);
    return { subtotal, deliveryFee, total, itemCount };
  }, [cart, isCustomer]);

  return (
    <CartContext.Provider
      value={{
        cart,
        totals,
        loading,
        updatingItemId,
        refreshCart,
        addItem,
        replaceCartAndAdd,
        updateQuantity,
        removeItem,
        clearCart,
        resetLocalCart,
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export function useCartContext() {
  const ctx = useContext(CartContext);
  if (!ctx) {
    throw new Error("useCartContext must be used inside CartProvider");
  }
  return ctx;
}
