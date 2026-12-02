import { useQueryClient } from "@tanstack/react-query";
import * as React from "react";
import { api } from "@/services/api";
import type { AuthStatusResponse } from "@/types/research";

interface AuthContextValue {
  status: AuthStatusResponse | null;
  isLoading: boolean;
  login: (accessKey: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [status, setStatus] = React.useState<AuthStatusResponse | null>(null);
  const [isLoading, setIsLoading] = React.useState(true);

  const refresh = React.useCallback(async () => {
    try {
      const data = await api.getAuthStatus();
      setStatus(data);
    } catch {
      setStatus({ auth_enabled: true, authenticated: false, configured: true });
    } finally {
      setIsLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void refresh();
  }, [refresh]);

  React.useEffect(() => {
    const handleExpired = () => {
      setStatus((prev) =>
        prev
          ? { ...prev, authenticated: false }
          : { auth_enabled: true, authenticated: false, configured: true }
      );
      queryClient.clear();
    };
    window.addEventListener("research-auth-expired", handleExpired);
    return () => window.removeEventListener("research-auth-expired", handleExpired);
  }, [queryClient]);

  const login = React.useCallback(
    async (accessKey: string) => {
      const next = await api.login(accessKey);
      setStatus(next);
      queryClient.invalidateQueries();
    },
    [queryClient]
  );

  const logout = React.useCallback(async () => {
    const next = await api.logout();
    setStatus(next);
    queryClient.clear();
  }, [queryClient]);

  const value = React.useMemo(
    () => ({ status, isLoading, login, logout, refresh }),
    [status, isLoading, login, logout, refresh]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useOptionalAuth(): AuthContextValue | null {
  return React.useContext(AuthContext);
}
