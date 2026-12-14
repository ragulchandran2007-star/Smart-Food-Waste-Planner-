import React, { createContext, useContext, useEffect, useState } from "react";
import { api, getAuthToken, setAuthToken } from "../services/api";
import type { AuthUser, LoginResponse } from "../types";

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string, role: "manager" | "viewer") => Promise<void>;
  verifyOtp: (email: string, otp: string) => Promise<void>;
  googleSignIn: (payload: { id_token?: string; demo_email?: string; demo_name?: string }) => Promise<void>;
  logout: () => void;
  isManager: boolean;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: true,
  login: async () => {},
  register: async () => {},
  verifyOtp: async () => {},
  googleSignIn: async () => {},
  logout: () => {},
  isManager: false,
});

export const useAuth = () => useContext(AuthContext);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const applySession = (res: LoginResponse) => {
    setAuthToken(res.access_token);
    setUser({
      username: res.username,
      email: res.email,
      full_name: res.full_name,
      role: res.role,
      auth_provider: res.auth_provider,
    });
  };

  useEffect(() => {
    const token = getAuthToken();
    if (!token) {
      api
        .refresh()
        .then(applySession)
        .catch(() => setUser(null))
        .finally(() => setLoading(false));
      return;
    }
    api
      .getMe()
      .then(setUser)
      .catch(() => {
        api
          .refresh()
          .then(applySession)
          .catch(() => {
            setAuthToken(null);
            setUser(null);
          });
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (username: string, password: string) => {
    applySession(await api.login(username, password));
  };

  const register = async (email: string, fullName: string, password: string, role: "manager" | "viewer") => {
    applySession(await api.register({ email, full_name: fullName, password, role }));
  };

  const verifyOtp = async (email: string, otp: string) => {
    applySession(await api.verifyOtp(email, otp));
  };

  const googleSignIn = async (payload: { id_token?: string; demo_email?: string; demo_name?: string }) => {
    applySession(await api.googleSignIn(payload));
  };

  const logout = () => {
    setAuthToken(null);
    setUser(null);
    api.logoutServer().catch(() => {});
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, login, register, verifyOtp, googleSignIn, logout, isManager: user?.role === "manager" }}
    >
      {children}
    </AuthContext.Provider>
  );
};
