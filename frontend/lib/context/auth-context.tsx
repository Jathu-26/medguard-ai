"use client";
import React, { createContext, useContext, useEffect, useState } from "react";
import { api, setAccessToken } from "../api-client";

type User = { id: string; email: string; role: string };
type Session = { access_token: string; user: User };
const AuthContext = createContext<{ user: User | null; ready: boolean; login: (email: string, password: string, register?: boolean, inviteCode?: string) => Promise<void>; logout: () => Promise<void> } | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    api.post<Session>("/api/auth/refresh").then(({ data }) => {
      setAccessToken(data.access_token);
      setUser(data.user);
    }).catch(() => {}).finally(() => setReady(true));
  }, []);
  async function login(email: string, password: string, register = false, inviteCode?: string) {
    const payload = register && inviteCode ? { email, password, invite_code: inviteCode } : { email, password };
    const { data } = await api.post<Session>(register ? "/api/auth/register" : "/api/auth/login", payload);
    setAccessToken(data.access_token);
    setUser(data.user);
  }
  async function logout() {
    try { await api.post("/api/auth/logout"); } finally {
      setAccessToken(null);
      setUser(null);
      window.location.reload();
    }
  }
  return <AuthContext.Provider value={{ user, ready, login, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("AuthProvider missing");
  return value;
}
