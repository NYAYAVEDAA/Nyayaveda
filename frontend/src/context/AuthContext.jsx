import { createContext, useContext, useEffect, useState } from "react";
import { notifyTabs } from "../components/DeviceGuard";
import { authApi } from "../api/authApi";

const AuthContext = createContext(null);

export const LAWYER_ROLES = new Set(["advocate", "senior", "junior"]);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadSession = async () => {
    try {
      const me = await authApi.me();
      setUser(me);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    // Purge any legacy localStorage tokens safely when migrating to HttpOnly cookies
    localStorage.removeItem("nyaya_access_token");
    localStorage.removeItem("nyaya_refresh_token");
    loadSession();
  }, []);

  const login = async (credentials) => {
    const data = await authApi.login(credentials);
    notifyTabs();
    setUser(data.user);
    return data.user;
  };

  const register = async (payload) => {
    const data = await authApi.register(payload);
    notifyTabs();
    setUser(data.user);
    return data.user;
  };

  const logout = async () => {
    await authApi.logout();
    notifyTabs();
    setUser(null);
  };

  const logoutAllDevices = async () => {
    await authApi.logoutAll();
    notifyTabs();
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        setUser,
        loading,
        login,
        register,
        logout,
        logoutAllDevices,
        refreshUser: loadSession,
        isLawyer: user ? LAWYER_ROLES.has(user.role) : false,
        isAdmin: user?.role === "admin",
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
