import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { apiFetch, getStoredToken, registerUnauthorizedHandler, setStoredToken } from "../lib/api";
import type { AuthResponse, MeResponse, UsageSummary, User } from "../types/api";

interface AuthContextValue {
  user: User | null;
  usage: UsageSummary | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string, displayName: string) => Promise<void>;
  logout: () => void;
  refreshMe: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const logout = useCallback(() => {
    setStoredToken(null);
    setUser(null);
    setUsage(null);
  }, []);

  const refreshMe = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setUsage(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiFetch<MeResponse>("/auth/me");
      setUser(me.user);
      setUsage(me.usage);
    } catch {
      setStoredToken(null);
      setUser(null);
      setUsage(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(logout);
    void refreshMe();
  }, [logout, refreshMe]);

  const login = useCallback(
    async (email: string, password: string) => {
      const res = await apiFetch<AuthResponse>(
        "/auth/login",
        {
          method: "POST",
          body: JSON.stringify({ email, password }),
        },
        { skipAuth: true },
      );
      setStoredToken(res.access_token);
      await refreshMe();
    },
    [refreshMe],
  );

  const signup = useCallback(
    async (email: string, password: string, displayName: string) => {
      const res = await apiFetch<AuthResponse>(
        "/auth/signup",
        {
          method: "POST",
          body: JSON.stringify({ email, password, display_name: displayName }),
        },
        { skipAuth: true },
      );
      setStoredToken(res.access_token);
      await refreshMe();
    },
    [refreshMe],
  );

  return (
    <AuthContext.Provider value={{ user, usage, loading, login, signup, logout, refreshMe }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
