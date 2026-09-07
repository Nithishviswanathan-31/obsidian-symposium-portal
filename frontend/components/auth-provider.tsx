"use client";

import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { getMe, login, logout, register, type User } from "@/lib/auth";

type AuthContextValue = {
  user: User | null;
  loading: boolean;
  error: string | null;
  signIn: (email: string, password: string) => Promise<User>;
  signUp: (email: string, fullName: string, password: string) => Promise<User>;
  signOut: () => Promise<void>;
  refresh: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const operation = useRef(0);

  const refresh = async () => {
    const currentOperation = ++operation.current;
    setLoading(true);
    try {
      const result = await getMe();
      if (currentOperation !== operation.current) return;
      setUser(result.user);
      setError(null);
    } catch (cause) {
      if (currentOperation !== operation.current) return;
      const status = typeof cause === "object" && cause && "status" in cause ? cause.status : undefined;
      setUser(null);
      setError(status === 401 ? null : cause instanceof Error ? cause.message : "Unable to load your session.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = window.setTimeout(() => void refresh(), 0);
    return () => window.clearTimeout(timer);
  }, []);

  const value = useMemo<AuthContextValue>(() => ({
    user,
    loading,
    error,
    refresh,
    signIn: async (email, password) => {
      const currentOperation = ++operation.current;
      setLoading(true);
      try {
        const result = await login(email, password);
        if (currentOperation !== operation.current) return result.user;
        setUser(result.user);
        setError(null);
        return result.user;
      } catch (cause) {
        if (currentOperation !== operation.current) throw cause;
        setUser(null);
        setError(cause instanceof Error ? cause.message : "Unable to sign in.");
        throw cause;
      } finally {
        setLoading(false);
      }
    },
    signUp: async (email, fullName, password) => {
      const currentOperation = ++operation.current;
      setLoading(true);
      try {
        const result = await register(email, fullName, password);
        if (currentOperation !== operation.current) return result.user;
        setUser(result.user);
        setError(null);
        return result.user;
      } catch (cause) {
        if (currentOperation !== operation.current) throw cause;
        setUser(null);
        setError(cause instanceof Error ? cause.message : "Unable to create your account.");
        throw cause;
      } finally {
        setLoading(false);
      }
    },
    signOut: async () => {
      ++operation.current;
      try {
        await logout();
      } finally {
        setUser(null);
      }
    },
  }), [error, loading, user]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
