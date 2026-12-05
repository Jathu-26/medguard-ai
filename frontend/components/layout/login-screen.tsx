"use client";
import { FormEvent, useState } from "react";
import { useAuth } from "../../lib/context/auth-context";

export function LoginScreen() {
  const { login } = useAuth();
  const [register, setRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [inviteCode, setInviteCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try { await login(email, password, register, inviteCode || undefined); }
    catch (err: unknown) {
      const data = (err as { response?: { data?: { detail?: string; error?: string } } })?.response?.data;
      setError(data?.detail || data?.error || "Authentication failed");
    }
    finally { setBusy(false); }
  }
  return <main className="min-h-screen flex items-center justify-center bg-slate-950 p-4"><form onSubmit={submit} className="w-full max-w-sm rounded-2xl bg-white p-8 space-y-4 shadow-xl">
    <h1 className="text-2xl font-bold text-slate-900">MedGuard AI</h1>
    <p className="text-sm text-slate-600">{register ? "Create an account" : "Sign in to review records"}</p>
    <label className="block text-sm text-slate-700">Email<input type="email" required autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} className="mt-1 w-full rounded border p-2 text-slate-900" /></label>
    <label className="block text-sm text-slate-700">Password<input type="password" required minLength={12} autoComplete={register ? "new-password" : "current-password"} value={password} onChange={e => setPassword(e.target.value)} className="mt-1 w-full rounded border p-2 text-slate-900" /></label>
    {register && <label className="block text-sm text-slate-700">Invite code (if required)<input type="text" autoComplete="off" value={inviteCode} onChange={e => setInviteCode(e.target.value)} placeholder="Optional unless required by server" className="mt-1 w-full rounded border p-2 text-slate-900" /></label>}
    {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    <button disabled={busy} className="w-full rounded bg-cyan-700 p-2 text-white disabled:opacity-50">{busy ? "Please wait…" : register ? "Create account" : "Sign in"}</button>
    <button type="button" onClick={() => setRegister(!register)} className="w-full text-sm text-cyan-700">{register ? "Already have an account? Sign in" : "Create an account"}</button>
  </form></main>;
}
