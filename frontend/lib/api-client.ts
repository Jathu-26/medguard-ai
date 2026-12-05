import axios, { AxiosProgressEvent } from "axios";
import {
  Alert,
  Allergy,
  AuditLogEntry,
  ChatAnswer,
  ChatHistory,
  DocumentPage,
  LabTrend,
  MedicalDocument,
  Medication,
  Overview,
  Patient,
  PatientCreate,
  PatientReviewerAssignment,
  ProcessingJob,
  ProcessResponse,
  TimelineEvent,
  UploadResponse,
  ProviderSearchResult,
  SpecialtyMatch,
  WorkerHealth,
} from "./types";

const API_BASE_URL =
  typeof window !== "undefined"
    ? ""
    : (process.env.INTERNAL_API_URL || "http://127.0.0.1:8000");

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 60000,
});

let accessToken: string | null = null;
export function setAccessToken(token: string | null) { accessToken = token; }
api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`;
  return config;
});
let refreshPromise: Promise<string> | null = null;
api.interceptors.response.use(undefined, async (error) => {
  const original = error.config;
  if (error.response?.status !== 401 || !original || original._retried || String(original.url).startsWith("/api/auth/")) {
    return Promise.reject(error);
  }
  original._retried = true;
  try {
    refreshPromise ??= axios.post<{ access_token: string }>("/api/auth/refresh").then(({ data }) => data.access_token).finally(() => { refreshPromise = null; });
    const token = await refreshPromise;
    setAccessToken(token);
    original.headers.Authorization = `Bearer ${token}`;
    return api.request(original);
  } catch {
    setAccessToken(null);
    if (typeof window !== "undefined") window.location.reload();
    return Promise.reject(error);
  }
});

export const apiClient = {
  // System Health
  async getHealth(): Promise<{ status: string }> {
    const { data } = await api.get("/health");
    return data;
  },
  async getReady(): Promise<{ status: string }> {
    const { data } = await api.get("/api/ready");
    return data;
  },
  async getWorkerHealth(): Promise<WorkerHealth> {
    const { data } = await api.get<WorkerHealth>("/api/admin/worker-health");
    return data;
  },
  async listAuditLogs(limit = 50): Promise<AuditLogEntry[]> {
    const { data } = await api.get<AuditLogEntry[]>("/api/admin/audit-logs", { params: { limit } });
    return data;
  },

  async listUsers(): Promise<Array<{ id: string; email: string; role: string; active: boolean }>> {
    const { data } = await api.get("/api/admin/users");
    return data;
  },
  async updateUser(id: string, role: string, active: boolean) {
    const { data } = await api.patch(`/api/admin/users/${id}`, { role, active });
    return data;
  },
  async resetUserPassword(
    id: string,
    newPassword?: string
  ): Promise<{ id: string; email: string; temporary_password: string | null }> {
    const { data } = await api.post<{ id: string; email: string; temporary_password: string | null }>(
      `/api/admin/users/${id}/reset-password`,
      newPassword ? { new_password: newPassword } : {}
    );
    return data;
  },
  async changePassword(
    currentPassword: string,
    newPassword: string
  ): Promise<{ access_token: string; user: { id: string; email: string; role: string } }> {
    const { data } = await api.post<{
      access_token: string;
      user: { id: string; email: string; role: string };
    }>("/api/auth/change-password", {
      current_password: currentPassword,
      new_password: newPassword,
    });
    setAccessToken(data.access_token);
    return data;
  },
  async listUnassignedPatients(): Promise<Array<{ id: string; name: string }>> {
    const { data } = await api.get("/api/admin/unassigned-patients");
    return data;
  },
  async assignPatient(id: string, ownerId: string) {
    const { data } = await api.patch(`/api/admin/patients/${id}/owner`, { owner_id: ownerId });
    return data;
  },

  // Patients
  async listPatients(): Promise<Patient[]> {
    const { data } = await api.get<Patient[]>("/api/patients");
    return data;
  },

  async getPatient(id: string): Promise<Patient> {
    const { data } = await api.get<Patient>(`/api/patients/${id}`);
    return data;
  },

  async createPatient(payload: PatientCreate): Promise<Patient> {
    const { data } = await api.post<Patient>("/api/patients", payload);
    return data;
  },

  async updatePatient(id: string, payload: PatientCreate): Promise<Patient> {
    const { data } = await api.put<Patient>(`/api/patients/${id}`, payload);
    return data;
  },

  async deletePatient(id: string): Promise<void> {
    await api.delete(`/api/patients/${id}`);
  },

  async listPatientReviewers(patientId: string): Promise<PatientReviewerAssignment[]> {
    const { data } = await api.get<PatientReviewerAssignment[]>(`/api/patients/${patientId}/reviewers`);
    return data;
  },

  async assignPatientReviewer(
    patientId: string,
    payload: { reviewer_id?: string; reviewer_email?: string }
  ): Promise<{ patient_id: string; reviewer_id: string; email: string }> {
    const { data } = await api.post(`/api/patients/${patientId}/reviewers`, payload);
    return data;
  },

  async removePatientReviewer(patientId: string, reviewerId: string): Promise<void> {
    await api.delete(`/api/patients/${patientId}/reviewers/${reviewerId}`);
  },

  // Demo
  async loadDemoPatient(): Promise<{ id: string; message: string }> {
    const { data } = await api.post<{ id: string; message: string }>("/api/demo/patient");
    return data;
  },

  // Analytics & Patient Clinical Data
  async getOverview(patientId: string): Promise<Overview> {
    const { data } = await api.get<Overview>(`/api/patients/${patientId}/overview`);
    return data;
  },

  async getTimeline(patientId: string): Promise<TimelineEvent[]> {
    const { data } = await api.get<TimelineEvent[]>(`/api/patients/${patientId}/timeline`);
    return data;
  },

  async getMedications(patientId: string): Promise<Medication[]> {
    const { data } = await api.get<Medication[]>(`/api/patients/${patientId}/medications`);
    return data;
  },

  async getAllergies(patientId: string): Promise<Allergy[]> {
    const { data } = await api.get<Allergy[]>(`/api/patients/${patientId}/allergies`);
    return data;
  },

  async getAlerts(patientId: string): Promise<Alert[]> {
    const { data } = await api.get<Alert[]>(`/api/patients/${patientId}/alerts`);
    return data;
  },

  async reviewAlert(patientId: string, alertId: string, status: string, reason?: string) {
    const { data } = await api.patch(`/api/patients/${patientId}/alerts/${alertId}/review`, { status, reason });
    return data;
  },

  async getAlertReviews(patientId: string, alertId: string): Promise<Array<{ id: string; status: string; reason?: string; created_at: string }>> {
    const { data } = await api.get(`/api/patients/${patientId}/alerts/${alertId}/reviews`);
    return data;
  },

  async getLabTrends(patientId: string): Promise<LabTrend[]> {
    const { data } = await api.get<LabTrend[]>(`/api/patients/${patientId}/lab-trends`);
    return data;
  },

  // Cross-Document Chat
  async askChat(
    patientId: string,
    question: string,
    sessionId?: string
  ): Promise<ChatAnswer> {
    const { data } = await api.post<ChatAnswer>(`/api/patients/${patientId}/chat`, {
      question,
      session_id: sessionId || null,
    });
    return data;
  },

  async chat(
    patientId: string,
    question: string,
    sessionId?: string
  ): Promise<ChatAnswer> {
    return this.askChat(patientId, question, sessionId);
  },

  async getChatHistory(
    patientId: string,
    sessionId?: string
  ): Promise<ChatHistory> {
    const { data } = await api.get<ChatHistory>(
      `/api/patients/${patientId}/chat/history`,
      { params: { session_id: sessionId } }
    );
    return data;
  },

  // Documents
  async listDocuments(patientId: string, q?: string): Promise<MedicalDocument[]> {
    const trimmed = q?.trim();
    const { data } = await api.get<MedicalDocument[]>(
      `/api/patients/${patientId}/documents`,
      trimmed ? { params: { q: trimmed } } : undefined
    );
    return data;
  },

  async getDocument(documentId: string): Promise<MedicalDocument> {
    const { data } = await api.get<MedicalDocument>(
      `/api/documents/${documentId}`
    );
    return data;
  },

  async getDocumentPages(documentId: string): Promise<DocumentPage[]> {
    const { data } = await api.get<DocumentPage[]>(
      `/api/documents/${documentId}/pages`
    );
    return data;
  },

  async downloadDocument(documentId: string, fileName: string): Promise<void> {
    const { data } = await api.get(`/api/documents/${documentId}/file`, { responseType: "blob" });
    const url = URL.createObjectURL(data);
    const link = document.createElement("a");
    link.href = url;
    link.download = fileName;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  },

  async deleteDocument(documentId: string): Promise<void> {
    await api.delete(`/api/documents/${documentId}`);
  },

  async uploadDocuments(
    patientId: string,
    files: File[],
    onProgress?: (progress: number) => void
  ): Promise<UploadResponse> {
    const formData = new FormData();
    for (const f of files) {
      formData.append("files", f);
    }
    const { data } = await api.post<UploadResponse>(
      `/api/patients/${patientId}/documents`,
      formData,
      {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: (progressEvent: AxiosProgressEvent) => {
          if (progressEvent.total && onProgress) {
            const percentCompleted = Math.round(
              (progressEvent.loaded * 100) / progressEvent.total
            );
            onProgress(percentCompleted);
          }
        },
      }
    );
    return data;
  },

  async processDocument(documentId: string): Promise<ProcessResponse> {
    const { data } = await api.post<ProcessResponse>(
      `/api/documents/${documentId}/process`
    );
    return data;
  },

  async getProcessingJob(jobId: string): Promise<ProcessingJob> {
    const { data } = await api.get<ProcessingJob>(`/api/processing/${jobId}`);
    return data;
  },

  async matchSpecialty(payload: { patient_id?: string; alert_id?: string; alert_type?: string; alert_category?: string; medicines?: string[]; lab_category?: string; risk_level?: string; confidence?: number }): Promise<SpecialtyMatch> {
    const { data } = await api.post<SpecialtyMatch>("/api/provider-recommendations/specialty", payload);
    return data;
  },

  async searchProviders(payload: { specialty: string; fallback_specialty?: string; location: string; availability_preference: string; radius_km?: number }): Promise<ProviderSearchResult> {
    const { data } = await api.post<ProviderSearchResult>("/api/provider-recommendations/search", payload);
    return data;
  },
};
