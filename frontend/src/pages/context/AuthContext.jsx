import {
  createContext,
  useContext,
  useEffect,
  useState,
} from "react";

import { apiRequest } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const verifySession = async () => {
      const token = sessionStorage.getItem("civicflow_token");

      if (!token) {
        setLoading(false);
        return;
      }

      try {
        const profile = await apiRequest("/auth/me");
        setUser(profile);
      } catch {
        sessionStorage.removeItem("civicflow_token");
        setUser(null);
      } finally {
        setLoading(false);
      }
    };

    verifySession();
  }, []);

  const login = async (email, password, expectedRole) => {
    const result = await apiRequest("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });

    sessionStorage.setItem("civicflow_token", result.access_token);

    try {
      const profile = await apiRequest("/auth/me");
      if (expectedRole && profile.role !== expectedRole) {
        throw new Error("This account belongs to a different role. Select the matching role and sign in again.");
      }
      setUser(profile);
      return profile;
    } catch (error) {
      sessionStorage.removeItem("civicflow_token");
      setUser(null);
      throw error;
    }
  };

  const logout = () => {
    sessionStorage.removeItem("civicflow_token");
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, login, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }

  return context;
}