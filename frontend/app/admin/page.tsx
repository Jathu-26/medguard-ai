"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiClient } from "../../lib/api-client";
import { useAuth } from "../../lib/context/auth-context";

export default function AdministrationPage() {
  const { user } = useAuth();
  const [message, setMessage] = useState("");
  const users = useQuery({ queryKey: ["admin-users"], queryFn: apiClient.listUsers, enabled: user?.role === "administrator" });
  const patients = useQuery({ queryKey: ["admin-unassigned"], queryFn: apiClient.listUnassignedPatients, enabled: user?.role === "administrator" });
  if (user?.role !== "administrator") return <p>Administrator access required.</p>;
  async function changeUser(id: string, role: string, active: boolean) {
    try { await apiClient.updateUser(id, role, active); await users.refetch(); setMessage("Account updated. Existing sessions were revoked."); }
    catch (error: any) { setMessage(error?.response?.data?.detail || "Account update failed"); }
  }
  async function assign(patientId: string, ownerId: string) {
    try { await apiClient.assignPatient(patientId, ownerId); await patients.refetch(); setMessage("Patient ownership assigned."); }
    catch (error: any) { setMessage(error?.response?.data?.detail || "Assignment failed"); }
  }
  return <div className="mx-auto max-w-4xl space-y-6">
    <h1 className="text-2xl font-bold">Administration</h1>
    <p role="status" className="text-sm text-slate-600">{message}</p>
    <section className="space-y-3"><h2 className="text-lg font-semibold">Accounts</h2>
      {users.isLoading && <p>Loading accounts…</p>}{users.isError && <p role="alert">Could not load accounts.</p>}
      {users.data?.map((entry) => <div key={entry.id} className="flex flex-wrap items-center gap-3 rounded border p-3 text-sm">
        <span className="min-w-48">{entry.email}</span>
        <select aria-label={`Role for ${entry.email}`} value={entry.role} onChange={(event) => changeUser(entry.id, event.target.value, entry.active)} className="rounded border p-2 text-slate-900">
          <option value="administrator">Administrator</option><option value="healthcare_professional">Healthcare professional</option><option value="clinical_reviewer">Clinical reviewer</option>
        </select>
        <button className="rounded border px-3 py-2" onClick={() => changeUser(entry.id, entry.role, !entry.active)}>{entry.active ? "Disable" : "Enable"}</button>
      </div>)}
    </section>
    <section className="space-y-3"><h2 className="text-lg font-semibold">Legacy patients without an owner</h2>
      <p className="text-sm text-slate-600">Assign each record after verifying its intended owner. Unassigned records remain accessible only to administrators.</p>
      {patients.isLoading && <p>Loading patients…</p>}{patients.isError && <p role="alert">Could not load patients.</p>}
      {patients.data?.length === 0 && <p>No unassigned patients.</p>}
      {patients.data?.map((patient) => <div key={patient.id} className="flex flex-wrap items-center gap-3 rounded border p-3 text-sm">
        <span className="min-w-48">{patient.name}</span>
        <select aria-label={`Assign ${patient.name}`} defaultValue="" onChange={(event) => event.target.value && assign(patient.id, event.target.value)} className="rounded border p-2 text-slate-900">
          <option value="">Choose owner</option>{users.data?.filter((candidate) => candidate.active).map((candidate) => <option key={candidate.id} value={candidate.id}>{candidate.email}</option>)}
        </select>
      </div>)}
    </section>
  </div>;
}
