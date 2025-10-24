"use client";

import React, {
  createContext,
  useContext,
  useState,
  useEffect,
  ReactNode,
} from "react";
import { useRouter, usePathname } from "next/navigation";
import { jwtDecode } from "jwt-decode";
import { toast } from "sonner";
import { api } from "../../lib/api"; // We'll create this file next

// Define the shape of the user (from the JWT payload)
interface User {
  sub: string; // The user's email/username
  exp: number;
}

// Define the shape of the AuthContext
export interface AuthContextType {
  user: User | null;
  token: string | null;
  loading: boolean;
  login: (token: string) => void;
  register: (token: string) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

// Define the AuthProvider component
export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    // Check for token in localStorage on initial load
    try {
      setLoading(true);
      const storedToken = localStorage.getItem("token");
      if (storedToken) {
        const decodedUser = jwtDecode<User>(storedToken);
        const isExpired = decodedUser.exp * 1000 < Date.now();

        if (isExpired) {
          handleLogout();
        } else {
          setUser(decodedUser);
          setToken(storedToken);
        }
      }
    } catch (error) {
      console.error("Invalid token:", error);
      handleLogout();
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // Listen for the custom 'force-logout' event from our api util
    const handleForceLogout = () => {
      handleLogout();
    };
    window.addEventListener("force-logout", handleForceLogout);
    return () => {
      window.removeEventListener("force-logout", handleForceLogout);
    };
  }, []);

  const setTokenAndUser = (token: string) => {
    try {
      const decodedUser = jwtDecode<User>(token);
      localStorage.setItem("token", token);
      setToken(token);
      setUser(decodedUser);
      setLoading(false);
    } catch (error) {
      console.error("Failed to decode token:", error);
      handleLogout();
    }
  };

  const login = (token: string) => {
    setTokenAndUser(token);
    toast.success("Login successful!");
    router.push("/"); // Redirect to dashboard
  };

  const register = (token: string) => {
    setTokenAndUser(token);
    toast.success("Registration successful!");
    router.push("/"); // Redirect to dashboard
  };

  const handleLogout = () => {
    setUser(null);
    setToken(null);
    localStorage.removeItem("token");
    setLoading(false);
    // Only redirect if not already on the auth page
    if (pathname !== "/auth") {
      router.push("/auth");
    }
  };

  const logout = () => {
    handleLogout();
    toast.info("You have been logged out.");
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

// Create the useAuth hook for easy consumption
export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
};

