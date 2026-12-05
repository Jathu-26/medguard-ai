"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../../lib/api-client";
import { useAuth } from "../../lib/context/auth-context";

export default function AdministrationPage() {
  const { user } = useAuth();
  const [message, setMessage] = useState("");
  const [selectedPatientId, setSelectedPatientId] = useState("");
  const isAdmin = user?.role === "administrator";
  const users = useQuery({ queryKey: ["admin-users"], queryFn: apiClient.listUsers, enabled: isAdmin });
  const patients = useQuery({ queryKey: ["admin-unassigned"], queryFn: apiClient.listUnassignedPatients, enabled: isAdmin });
  const allPatients = useQuery({ queryKey: ["admin-all-patients"], queryFn: apiClient.listPatients, enabled: isAdmin });
  const assignedReviewers = useQuery({
    queryKey: ["admin-patient-reviewers", selectedPatientId],
    queryFn: () => (selectedPatientId ? apiClient.listPatientReviewers(selectedPatientId) : []),
    enabled: isAdmin && !!selectedPatientId,
  });
  const worker = useQuery({ queryKey: ["admin-worker-health"], queryFn: apiClient.getWorkerHealth, enabled: isAdmin, refetchInterval: 15000 });
  const auditLogs = useQuery({ queryKey: ["admin-audit-logs"], queryFn: () => apiClient.listAuditLogs(50), enabled: isAdmin });

  if (!isAdmin) return <p>Administrator access required.</p>;

  async function changeUser(id: string, role: string, active: boolean) {
    try {
      await apiClient.updateUser(id, role, active);
      await Promise.all([users.refetch(), auditLogs.refetch()]);
      setMessage("Account updated. Existing sessions were revoked.");
    } catch (error: unknown) {
      const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setMessage(detail || "Account update failed");
    }
  }

  async function resetPassword(id: string, email: string) {
    try {
      const res = await apiClient.resetUserPassword(id);
      await auditLogs.refetch();
      setMessage(
        res.temporary_password
          ? `Password reset for ${email}. Temporary password (shown once): ${res.temporary_password} — all existing sessions revoked.`
          : `Password reset for ${email}. Existing sessions revoked.`
      );
    } catch (error: unknown) {
      const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setMessage(detail || "Password reset failed");
    }
  }

  async function assign(patientId: string, ownerId: string) {
    try {
      await apiClient.assignPatient(patientId, ownerId);
      await Promise.all([patients.refetch(), allPatients.refetch(), auditLogs.refetch()]);
      setMessage("Patient ownership assigned.");
    } catch (error: unknown) {
      const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setMessage(detail || "Assignment failed");
    }
  }

  async function assignReviewer(patientId: string, reviewerId: string) {
    try {
      await apiClient.assignPatientReviewer(patientId, { reviewer_id: reviewerId });
      await Promise.all([assignedReviewers.refetch(), auditLogs.refetch()]);
      setMessage("Clinical reviewer assigned to patient care team.");
    } catch (error: unknown) {
      const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setMessage(detail || "Reviewer assignment failed");
    }
  }

  async function revokeReviewer(patientId: string, reviewerId: string) {
    try {
      await apiClient.removePatientReviewer(patientId, reviewerId);
      await Promise.all([assignedReviewers.refetch(), auditLogs.refetch()]);
      setMessage("Clinical reviewer removed from patient care team.");
    } catch (error: unknown) {
      const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setMessage(detail || "Could not remove reviewer");
    }
  }

  const activeReviewers = users.data?.filter((u) => u.active && u.role === "clinical_reviewer") ?? [];

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold">Administration</h1>
        <p role="status" className="text-sm text-slate-600 dark:text-slate-400 mt-1">{message}</p>
      </div>

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Background Worker Health</h2>
          <button
            type="button"
            onClick={() => worker.refetch()}
            className="rounded border px-3 py-1 text-xs hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            Refresh
          </button>
        </div>
        {worker.isLoading && <p className="text-sm">Checking worker heartbeats…</p>}
        {worker.isError && <p role="alert" className="text-sm text-rose-600">Could not load worker health.</p>}
        {worker.data && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
            <div className="rounded-lg border p-3">
              <div className="text-xs text-slate-500">Status</div>
              <div className={`font-bold ${worker.data.healthy ? "text-emerald-600" : "text-rose-600"}`}>
                {worker.data.healthy ? "Healthy" : "No Active Worker"}
              </div>
            </div>
            <div className="rounded-lg border p-3">
              <div className="text-xs text-slate-500">Active Workers (last 30s)</div>
              <div className="font-bold">{worker.data.active_workers}</div>
            </div>
            <div className="rounded-lg border p-3">
              <div className="text-xs text-slate-500">Queued Jobs</div>
              <div className="font-bold">{worker.data.queued_jobs}</div>
            </div>
          </div>
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Accounts</h2>
        {users.isLoading && <p>Loading accounts…</p>}
        {users.isError && <p role="alert">Could not load accounts.</p>}
        {users.data?.map((entry) => (
          <div key={entry.id} className="flex flex-wrap items-center gap-3 rounded border p-3 text-sm">
            <span className="min-w-48">{entry.email}</span>
            <select
              aria-label={`Role for ${entry.email}`}
              value={entry.role}
              onChange={(event) => changeUser(entry.id, event.target.value, entry.active)}
              className="rounded border p-2 text-slate-900"
            >
              <option value="administrator">Administrator</option>
              <option value="healthcare_professional">Healthcare professional</option>
              <option value="clinical_reviewer">Clinical reviewer</option>
            </select>
            <button
              type="button"
              className="rounded border px-3 py-2"
              onClick={() => changeUser(entry.id, entry.role, !entry.active)}
            >
              {entry.active ? "Disable" : "Enable"}
            </button>
            <button
              type="button"
              className="rounded border px-3 py-2 text-amber-700 dark:text-amber-400 hover:bg-amber-50 dark:hover:bg-amber-950/40"
              onClick={() => resetPassword(entry.id, entry.email)}
            >
              Reset Password
            </button>
          </div>
        ))}
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Legacy patients without an owner</h2>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Assign each record after verifying its intended owner. Unassigned records remain accessible only to administrators.
        </p>
        {patients.isLoading && <p>Loading patients…</p>}
        {patients.isError && <p role="alert">Could not load patients.</p>}
        {patients.data?.length === 0 && <p className="text-sm text-slate-500">No unassigned patients.</p>}
        {patients.data?.map((patient) => (
          <div key={patient.id} className="flex flex-wrap items-center gap-3 rounded border p-3 text-sm">
            <span className="min-w-48">{patient.name}</span>
            <select
              aria-label={`Assign ${patient.name}`}
              defaultValue=""
              onChange={(event) => event.target.value && assign(patient.id, event.target.value)}
              className="rounded border p-2 text-slate-900"
            >
              <option value="">Choose owner</option>
              {users.data?.filter((candidate) => candidate.active).map((candidate) => (
                <option key={candidate.id} value={candidate.id}>{candidate.email}</option>
              ))}
            </select>
          </div>
        ))}
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Care-Team Clinical Reviewer Assignments</h2>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Assign active clinical reviewers to specific patients for read-only review and alert adjudication without changing patient ownership.
        </p>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <select
            aria-label="Select patient for reviewer assignment"
            value={selectedPatientId}
            onChange={(e) => setSelectedPatientId(e.target.value)}
            className="rounded border p-2 text-slate-900 min-w-56"
          >
            <option value="">Choose patient</option>
            {allPatients.data?.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
          {selectedPatientId && (
            <select
              aria-label="Assign clinical reviewer"
              defaultValue=""
              onChange={(e) => {
                if (e.target.value) {
                  void assignReviewer(selectedPatientId, e.target.value);
                  e.target.value = "";
                }
              }}
              className="rounded border p-2 text-slate-900 min-w-56"
            >
              <option value="">+ Assign clinical reviewer</option>
              {activeReviewers.map((rev) => (
                <option key={rev.id} value={rev.id}>{rev.email}</option>
              ))}
            </select>
          )}
        </div>
        {selectedPatientId && (
          <div className="space-y-2">
            {assignedReviewers.data?.length === 0 && (
              <p className="text-xs text-slate-500">No clinical reviewers assigned to this patient.</p>
            )}
            {assignedReviewers.data?.map((rev) => (
              <div key={rev.reviewer_id} className="flex items-center justify-between rounded border p-2.5 text-xs">
                <span>{rev.email}</span>
                <button
                  type="button"
                  onClick={() => void revokeReviewer(selectedPatientId, rev.reviewer_id)}
                  className="rounded border px-2.5 py-1 text-rose-600 hover:bg-rose-50"
                >
                  Revoke access
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Recent Audit Trail</h2>
          <button
            type="button"
            onClick={() => auditLogs.refetch()}
            className="rounded border px-3 py-1 text-xs hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            Refresh
          </button>
        </div>
        {auditLogs.isLoading && <p className="text-sm">Loading audit logs…</p>}
        {auditLogs.isError && <p role="alert" className="text-sm text-rose-600">Could not load audit logs.</p>}
        {auditLogs.data && auditLogs.data.length > 0 && (
          <div className="overflow-x-auto rounded border">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-100 dark:bg-slate-900 text-slate-500 uppercase">
                <tr>
                  <th className="p-2.5">Timestamp</th>
                  <th className="p-2.5">User</th>
                  <th className="p-2.5">Action</th>
                  <th className="p-2.5">Resource</th>
                  <th className="p-2.5">Outcome</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {auditLogs.data.map((entry) => (
                  <tr key={entry.id}>
                    <td className="p-2.5 whitespace-nowrap">{new Date(entry.created_at).toLocaleString()}</td>
                    <td className="p-2.5">{entry.user_email || entry.user_id || "anonymous"}</td>
                    <td className="p-2.5 font-mono">{entry.action}</td>
                    <td className="p-2.5 font-mono">
                      {entry.resource_type ? `${entry.resource_type}:${entry.resource_id || "-"}` : "-"}
                    </td>
                    <td className="p-2.5">{entry.outcome}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
