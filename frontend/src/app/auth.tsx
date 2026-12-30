import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { apiClient, ApiError } from "../services/api";
import type { UserRead } from "../types/api";

interface AuthContextValue {
  user: UserRead | null;
  status: "loading" | "authenticated" | "unauthenticated";
  refresh: () => Promise<void>;
  login: (email: string, password: string) => Promise<UserRead>;
  register: (
    email: string,
    password: string,
    displayName: string,
  ) => Promise<UserRead>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserRead | null>(null);
  const [status, setStatus] = useState<
    "loading" | "authenticated" | "unauthenticated"
  >("loading");

  const refresh = useCallback(async () => {
    try {
      const me = await apiClient.get<UserRead>("/api/v1/auth/me");
      setUser(me);
      setStatus("authenticated");
    } catch (error) {
      if (
        error instanceof ApiError &&
        (error.status === 401 || error.status === 503 || error.status === 0)
      ) {
        setUser(null);
        setStatus("unauthenticated");
      } else {
        setUser(null);
        setStatus("unauthenticated");
      }
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const me = await apiClient.post<UserRead>("/api/v1/auth/login", {
      email,
      password,
    });
    setUser(me);
    setStatus("authenticated");
    return me;
  }, []);

  const register = useCallback(
    async (email: string, password: string, displayName: string) => {
      const me = await apiClient.post<UserRead>("/api/v1/auth/register", {
        email,
        password,
        display_name: displayName.trim() || null,
      });
      setUser(me);
      setStatus("authenticated");
      return me;
    },
    [],
  );

  const logout = useCallback(async () => {
    try {
      await apiClient.post("/api/v1/auth/logout");
    } finally {
      setUser(null);
      setStatus("unauthenticated");
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, status, refresh, login, register, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
