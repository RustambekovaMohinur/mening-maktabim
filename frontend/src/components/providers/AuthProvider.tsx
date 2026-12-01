"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import {
  apiRequest,
  clearStoredTokens,
  getStoredTokens,
  saveStoredTokens,
  subscribeAuthLogout,
} from "@/lib/api";
import type {
  MeResponse,
  StudentProgress,
  TokenResponse,
  UserRole,
} from "@/lib/types";

interface RegisterInput {
  email: string;
  password: string;
  full_name: string;
  role: UserRole;
  phone?: string;
  school_id?: number;
}

interface AuthContextValue {
  user: MeResponse | null;
  progress: StudentProgress | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<MeResponse>;
  register: (payload: RegisterInput) => Promise<MeResponse>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<MeResponse | null>;
  refreshProgress: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<MeResponse | null>(null);
  const [progress, setProgress] = useState<StudentProgress | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const loadProgressForUser = useCallback(async (me: MeResponse | null) => {
    if (!me || me.role !== "student") {
      setProgress(null);
      return;
    }
    try {
      const prog = await apiRequest<StudentProgress>(
        `/api/v1/gamification/progress/${me.id}`
      );
      setProgress(prog);
    } catch {
      setProgress(null);
    }
  }, []);

  const refreshUser = useCallback(async (): Promise<MeResponse | null> => {
    const { accessToken, refreshToken } = getStoredTokens();
    if (!accessToken && !refreshToken) {
      setUser(null);
      setProgress(null);
      return null;
    }
    try {
      const me = await apiRequest<MeResponse>("/api/v1/auth/me");
      setUser(me);
      await loadProgressForUser(me);
      return me;
    } catch {
      clearStoredTokens();
      setUser(null);
      setProgress(null);
      return null;
    }
  }, [loadProgressForUser]);

  const refreshProgress = useCallback(async () => {
    await loadProgressForUser(user);
  }, [loadProgressForUser, user]);

  useEffect(() => {
    let active = true;
    (async () => {
      await refreshUser();
      if (active) setLoading(false);
    })();

    const unsubscribe = subscribeAuthLogout(() => {
      setUser(null);
      setProgress(null);
      router.replace("/login");
    });

    return () => {
      active = false;
      unsubscribe();
    };
  }, [refreshUser, router]);

  const login = useCallback(
    async (email: string, password: string): Promise<MeResponse> => {
      const data = await apiRequest<TokenResponse>("/api/v1/auth/login", {
        method: "POST",
        body: { email: email.trim(), password },
        skipAuth: true,
      });
      saveStoredTokens(data.access_token, data.refresh_token);
      const me = await apiRequest<MeResponse>("/api/v1/auth/me");
      setUser(me);
      await loadProgressForUser(me);
      return me;
    },
    [loadProgressForUser]
  );

  const register = useCallback(
    async (payload: RegisterInput): Promise<MeResponse> => {
      const data = await apiRequest<TokenResponse>("/api/v1/auth/register", {
        method: "POST",
        body: {
          email: payload.email.trim(),
          password: payload.password,
          full_name: payload.full_name.trim(),
          role: payload.role,
          phone: payload.phone?.trim() || undefined,
          school_id: payload.school_id ?? 1,
        },
        skipAuth: true,
      });
      saveStoredTokens(data.access_token, data.refresh_token);
      const me = await apiRequest<MeResponse>("/api/v1/auth/me");
      setUser(me);
      await loadProgressForUser(me);
      return me;
    },
    [loadProgressForUser]
  );

  const logout = useCallback(async () => {
    const { refreshToken } = getStoredTokens();
    try {
      await apiRequest("/api/v1/auth/logout", {
        method: "POST",
        body: refreshToken ? { refresh_token: refreshToken } : {},
      });
    } catch {
      // Clear local session even if server already revoked token
    } finally {
      clearStoredTokens();
      setUser(null);
      setProgress(null);
      router.replace("/login");
    }
  }, [router]);

  return (
    <AuthContext.Provider
      value={{
        user,
        progress,
        loading,
        login,
        register,
        logout,
        refreshUser,
        refreshProgress,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
