import React, { createContext, useContext, useEffect, useState } from "react";
import { api, setAuthToken } from "../services/api";
import type { AuthUser, LoginResponse } from "../types";

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string, inviteToken?: string) => Promise<void>;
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
      organization_id: res.organization_id,
      can_manage: res.can_manage,
      auth_provider: res.auth_provider,
    });
  };

  useEffect(() => {
    api
      .refresh()
      .then(applySession)
      .catch(() => {
        setAuthToken(null);
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (username: string, password: string) => {
    applySession(await api.login(username, password));
  };

  const register = async (email: string, fullName: string, password: string, inviteToken?: string) => {
    await api.register({
      email,
      full_name: fullName,
      password,
      ...(inviteToken ? { invite_token: inviteToken } : {}),
    });
  };

  const verifyOtp = async (email: string, otp: string) => {
    applySession(await api.verifyOtp(email, otp));
  };

  const googleSignIn = async (payload: { id_token?: string; demo_email?: string; demo_name?: string }) => {
    applySession(await api.googleSignIn(payload));
  };

  const logout = () => {
    api.logoutServer().catch(() => {});
    setAuthToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        register,
        verifyOtp,
        googleSignIn,
        logout,
        isManager: Boolean(user?.role === "manager" || user?.can_manage),
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};
