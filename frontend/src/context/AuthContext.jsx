import { createContext, useCallback, useContext, useEffect, useState } from "react";
import authService from "../services/authService";
import { useToast } from "../hooks/useToast";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const { showToast } = useToast();

  const loadSession = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await authService.getMe();
      setUser(res.data?.user || null);
    } catch {
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  useEffect(() => {
    const handleExpired = () => {
      setUser(null);
      showToast("Your session expired. Please sign in again.", "warning");
    };
    window.addEventListener("auth:expired", handleExpired);
    return () => window.removeEventListener("auth:expired", handleExpired);
  }, [showToast]);

  const login = async (email, password) => {
    const res = await authService.login({ email, password });
    const loggedInUser = res.data?.user || null;
    setUser(loggedInUser);
    return loggedInUser;
  };

  const registerCustomer = async (payload) => {
    return authService.registerCustomer(payload);
  };

  const registerRestaurant = async (payload) => {
    return authService.registerRestaurant(payload);
  };

  const registerDelivery = async (payload) => {
    return authService.registerDelivery(payload);
  };

  const logout = async () => {
    try {
      await authService.logout();
    } catch {
      // Clear local session state even if cookie was already absent
    } finally {
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        isLoading,
        login,
        logout,
        registerCustomer,
        registerRestaurant,
        registerDelivery,
        refreshSession: loadSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuthContext() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuthContext must be used inside AuthProvider");
  }
  return ctx;
}
