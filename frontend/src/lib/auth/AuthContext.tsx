"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { apiClient, type UserProfile } from "@/lib/api";
import { canApproveHitl, canManageKnowledge } from "./rbac";

const STORAGE_ACCESS_KEY = "nexora_occ_access_token";
const STORAGE_REFRESH_KEY = "nexora_occ_refresh_token";
const STORAGE_USER_KEY = "nexora_occ_user";

export interface AuthContextValue {
  user: UserProfile | null;
  accessToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  canApprove: boolean;
  canManageKnowledge: boolean;
  login: (email: string, password: string) => Promise<UserProfile>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function readStorage(key: string): string | null {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    return window.sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStorage(key: string, value: string | null): void {
  if (typeof window === "undefined") {
    return;
  }
  try {
    if (value === null) {
      window.sessionStorage.removeItem(key);
    } else {
      window.sessionStorage.setItem(key, value);
    }
  } catch {
    // Ignore storage quota or privacy-mode exceptions
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const persistSession = useCallback(
    (token: string, refresh: string, profile: UserProfile) => {
      setAccessToken(token);
      setUser(profile);
      writeStorage(STORAGE_ACCESS_KEY, token);
      writeStorage(STORAGE_REFRESH_KEY, refresh);
      writeStorage(STORAGE_USER_KEY, JSON.stringify(profile));
      apiClient.setTokenGetter(() => token);
    },
    []
  );

  const logout = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    writeStorage(STORAGE_ACCESS_KEY, null);
    writeStorage(STORAGE_REFRESH_KEY, null);
    writeStorage(STORAGE_USER_KEY, null);
    apiClient.setTokenGetter(() => null);
  }, []);

  // Rehydrate JWT session from sessionStorage and validate against /auth/me
  useEffect(() => {
    let active = true;

    async function hydrate() {
      const storedAccess = readStorage(STORAGE_ACCESS_KEY);
      const storedRefresh = readStorage(STORAGE_REFRESH_KEY);

      if (!storedAccess) {
        if (active) {
          setIsLoading(false);
        }
        return;
      }

      apiClient.setTokenGetter(() => storedAccess);

      try {
        const profile = await apiClient.auth.me();
        if (active) {
          setAccessToken(storedAccess);
          setUser(profile);
          writeStorage(STORAGE_USER_KEY, JSON.stringify(profile));
        }
      } catch {
        // Attempt silent token rotation via refresh token
        if (storedRefresh) {
          try {
            const refreshed = await apiClient.auth.refresh({
              refresh_token: storedRefresh,
            });
            if (active) {
              persistSession(
                refreshed.access_token,
                refreshed.refresh_token,
                refreshed.user
              );
            }
          } catch {
            if (active) {
              logout();
            }
          }
        } else if (active) {
          logout();
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    }

    void hydrate();
    return () => {
      active = false;
    };
  }, [logout, persistSession]);

  const login = useCallback(
    async (email: string, password: string): Promise<UserProfile> => {
      const response = await apiClient.auth.login({ email, password });
      persistSession(
        response.access_token,
        response.refresh_token,
        response.user
      );
      return response.user;
    },
    [persistSession]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      accessToken,
      isAuthenticated: Boolean(user && accessToken),
      isLoading,
      canApprove: canApproveHitl(user?.role),
      canManageKnowledge: canManageKnowledge(user?.role),
      login,
      logout,
    }),
    [user, accessToken, isLoading, login, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}
