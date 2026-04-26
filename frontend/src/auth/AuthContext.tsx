import React, { createContext, useContext, useMemo, useState } from "react";
import {
  clearSession,
  getStoredToken,
  getStoredUser,
  SessionUser,
} from "../api/client";
import { login as apiLogin } from "../api";

interface AuthValue {
  user: SessionUser | null;
  isAuthenticated: boolean;
  signIn: (username: string, password: string) => Promise<void>;
  signOut: () => void;
}

const AuthContext = createContext<AuthValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const [user, setUser] = useState<SessionUser | null>(() =>
    getStoredToken() ? getStoredUser() : null
  );

  const value = useMemo<AuthValue>(
    () => ({
      user,
      isAuthenticated: !!user,
      signIn: async (username, password) => {
        const u = await apiLogin(username, password);
        setUser(u);
      },
      signOut: () => {
        clearSession();
        setUser(null);
      },
    }),
    [user]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
