import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import {
  apiClient,
  setAccessToken,
  setSessionExpiredHandler,
} from "@/services/api";
import type { AuthenticatedUser, LoginPayload, RegisterPayload } from "@/types/auth";

interface AuthContextValue {
  user: AuthenticatedUser | null;
  isAuthenticated: boolean;
  isInitializing: boolean;
  sessionExpired: boolean;
  clearSessionExpired: () => void;
  login: (payload: LoginPayload) => Promise<AuthenticatedUser>;
  register: (payload: RegisterPayload) => Promise<AuthenticatedUser>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [isInitializing, setIsInitializing] = useState(true);
  const [sessionExpired, setSessionExpired] = useState(false);

  const clearSessionExpired = useCallback(() => {
    setSessionExpired(false);
  }, []);

  useEffect(() => {
    setSessionExpiredHandler(() => {
      setUser(null);
      setAccessToken(null);
      setSessionExpired(true);
    });
    return () => setSessionExpiredHandler(null);
  }, []);

  useEffect(() => {
    let active = true;
    async function restoreSession() {
      try {
        const res = await apiClient.refresh();
        if (!active) return;
        setAccessToken(res.access_token);
        setUser(res.user);
      } catch {
        if (!active) return;
        setAccessToken(null);
        setUser(null);
      } finally {
        if (active) setIsInitializing(false);
      }
    }
    void restoreSession();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (payload: LoginPayload): Promise<AuthenticatedUser> => {
    const res = await apiClient.login(payload);
    setAccessToken(res.access_token);
    setUser(res.user);
    setSessionExpired(false);
    return res.user;
  }, []);

  const register = useCallback(async (payload: RegisterPayload): Promise<AuthenticatedUser> => {
    return await apiClient.register(payload);
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    try {
      await apiClient.logout();
    } finally {
      setAccessToken(null);
      setUser(null);
      setSessionExpired(false);
    }
  }, []);

  const refreshUser = useCallback(async (): Promise<void> => {
    const profile = await apiClient.getMe();
    setUser(profile);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: user !== null,
        isInitializing,
        sessionExpired,
        clearSessionExpired,
        login,
        register,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
