"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Server,
  Sparkles,
  Shield,
  RotateCw,
  Database,
  Lock,
  Info,
  KeyRound,
} from "lucide-react";
import { usePatient } from "../../lib/context/patient-context";
import { useAuth } from "../../lib/context/auth-context";
import { useToast } from "../../lib/context/toast-context";
import { apiClient } from "../../lib/api-client";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "../../components/ui/card";
import { Button } from "../../components/ui/button";
import { Badge } from "../../components/ui/badge";
import { Input } from "../../components/ui/input";
import { MEDICAL_DISCLAIMER, PRIVACY_NOTICE } from "../../lib/utils";

interface ProbeState {
  health: { status: string; error?: string } | null;
  ready: { status: string; error?: string } | null;
}

export default function SettingsPage() {
  const { loadDemoPatient, isDemoLoading } = usePatient();
  const { user } = useAuth();
  const isReviewer = user?.role === "clinical_reviewer";
  const { success, error } = useToast();

  const [probe, setProbe] = useState<ProbeState>({ health: null, ready: null });
  const [isCheckingHealth, setIsCheckingHealth] = useState(false);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isChangingPassword, setIsChangingPassword] = useState(false);

  async function handlePasswordChange(e: React.FormEvent) {
    e.preventDefault();
    if (newPassword.length < 12) {
      error("Weak Password", "New password must be at least 12 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      error("Password Mismatch", "New password and confirmation do not match.");
      return;
    }
    setIsChangingPassword(true);
    try {
      await apiClient.changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      success("Password Updated", "Your password was updated and other active sessions were revoked.");
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } }; message?: string })?.response?.data?.detail ||
        (err as Error)?.message ||
        "Could not update password.";
      error("Password Update Failed", detail);
    } finally {
      setIsChangingPassword(false);
    }
  }

  const runProbe = useCallback(async (): Promise<ProbeState> => {
    let healthRes: { status: string; error?: string };
    let readyRes: { status: string; error?: string };
    try {
      healthRes = await apiClient.getHealth();
    } catch (err: unknown) {
      healthRes = { status: "offline", error: (err as Error)?.message || "Unreachable" };
    }
    try {
      readyRes = await apiClient.getReady();
    } catch (err: unknown) {
      readyRes = { status: "unavailable", error: (err as Error)?.message || "Database unavailable" };
    }
    return { health: healthRes, ready: readyRes };
  }, []);

  const checkHealth = useCallback(async (showToast = false) => {
    setIsCheckingHealth(true);
    const result = await runProbe();
    setProbe(result);
    if (showToast) {
      if (result.health?.status === "ok" && result.ready?.status === "ready") {
        success("Backend & Database Ready", "FastAPI server and database responded healthy.");
      } else {
        error("System Degraded", "Backend health or database readiness probe failed.");
      }
    }
    setIsCheckingHealth(false);
  }, [runProbe, success, error]);

  useEffect(() => {
    let active = true;
    void runProbe().then((result) => {
      if (active) setProbe(result);
    });
    return () => {
      active = false;
    };
  }, [runProbe]);

  const isHealthy = probe.health?.status === "ok" || probe.health?.status === "healthy";
  const isReady = probe.ready?.status === "ready";

  return (
    <div className="max-w-4xl mx-auto space-y-6 animate-fade-in">
      <div>
        <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100">
          System Configuration & Settings
        </h2>
        <p className="text-xs md:text-sm text-slate-500 dark:text-slate-400">
          Inspect live backend connectivity, database readiness, and synthetic demo data
        </p>
      </div>

      {/* Backend API & Database Readiness */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Server className="w-5 h-5 text-sky-600" />
              <CardTitle className="text-base">FastAPI Backend & Database Status</CardTitle>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant={isHealthy ? "teal" : "destructive"}>
                API: {isHealthy ? "Online" : "Offline"}
              </Badge>
              <Badge variant={isReady ? "teal" : "warning"}>
                DB: {isReady ? "Ready" : "Unavailable"}
              </Badge>
            </div>
          </div>
          <CardDescription>
            Browser requests are proxied securely via the same-origin Next.js gateway (/api/*)
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-4">
          <div className="flex items-center justify-between rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 px-4 py-3 text-xs">
            <div>
              <span className="font-semibold text-slate-700 dark:text-slate-300">Active Proxy Gateway: </span>
              <code className="font-mono text-sky-700 dark:text-sky-400">/api/* → FastAPI Backend</code>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => checkHealth(true)}
              isLoading={isCheckingHealth}
              className="gap-1.5 shrink-0 text-xs"
            >
              <RotateCw className="w-3.5 h-3.5" />
              <span>Run Live Probe</span>
            </Button>
          </div>

          {(probe.health || probe.ready) && (
            <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 text-xs font-mono space-y-1">
              <p className="font-bold text-slate-700 dark:text-slate-300">
                Live Health & Readiness Payload:
              </p>
              <pre className="text-slate-600 dark:text-slate-400 overflow-x-auto text-[11px]">
                {JSON.stringify(probe, null, 2)}
              </pre>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Account Security: Change Password */}
      {user && (
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <KeyRound className="w-5 h-5 text-sky-600" />
              <CardTitle className="text-base">Account Security & Password</CardTitle>
            </div>
            <CardDescription>
              Rotate your password for {user.email}. Changing your password immediately revokes all other active sessions.
            </CardDescription>
          </CardHeader>

          <CardContent>
            <form onSubmit={handlePasswordChange} className="space-y-3 max-w-md">
              <Input
                type="password"
                autoComplete="current-password"
                placeholder="Current password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                required
              />
              <Input
                type="password"
                autoComplete="new-password"
                placeholder="New password (minimum 12 characters)"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                minLength={12}
                required
              />
              <Input
                type="password"
                autoComplete="new-password"
                placeholder="Confirm new password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                minLength={12}
                required
              />
              <Button type="submit" size="sm" isLoading={isChangingPassword} className="text-xs">
                Update Password
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Demo Patient Profile Loader */}
      {!isReviewer && (
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Database className="w-5 h-5 text-teal-600" />
              <CardTitle className="text-base">Clinical Demo Data Initializer</CardTitle>
            </div>
            <CardDescription>
              Seed synthetic EHR records with Warfarin + Aspirin interaction, Amoxicillin + Penicillin allergy conflict, Metformin dosage conflict, and longitudinal glucose/HbA1c labs.
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-3">
            <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
              Loading the demo patient creates an isolated synthetic profile with 4 linked encounters (Prescription, Doctor Note, Laboratory Report, and Discharge Summary).
            </p>

            <Button
              variant="teal"
              onClick={() => loadDemoPatient()}
              isLoading={isDemoLoading}
              className="gap-2 text-xs shadow-sm font-semibold"
            >
              <Sparkles className="w-4 h-4" />
              <span>Seed Synthetic Demo Patient</span>
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Healthcare Compliance & Disclaimer */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <Shield className="w-5 h-5 text-indigo-600" />
            <CardTitle className="text-base">Compliance & Privacy Guidelines</CardTitle>
          </div>
          <CardDescription>
            Data governance, anonymization policies, and clinical safety guardrails
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-4 text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200/80 dark:border-slate-800 space-y-2">
            <div className="flex items-center gap-2 font-bold text-slate-900 dark:text-slate-100">
              <Lock className="w-4 h-4 text-indigo-600" />
              <span>Demonstration Privacy & Data Governance Notice</span>
            </div>
            <p>{PRIVACY_NOTICE}</p>
          </div>

          <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-900 dark:text-amber-200 space-y-2">
            <div className="flex items-center gap-2 font-bold text-amber-800 dark:text-amber-300">
              <Info className="w-4 h-4 text-amber-600" />
              <span>Medical AI Disclaimer</span>
            </div>
            <p>{MEDICAL_DISCLAIMER}</p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
