import type { ModelStatus, ReferenceRecord, ReportSummary, VerificationReport } from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000/api").replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, init);
  } catch {
    throw new Error("Cannot reach the VAJRA-NET API. Check that the backend is running.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? `Request failed (${response.status}).`);
  }
  return response.json() as Promise<T>;
}

async function requestBlob(path: string, key: string): Promise<Blob> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: { Authorization: `Bearer ${key}` },
    });
  } catch {
    throw new Error("Cannot reach the VAJRA-NET API. Check that the backend is running.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? `Request failed (${response.status}).`);
  }
  return response.blob();
}

export const api = {
  health: () => request<{ status: string; database: string }>("/health"),
  verifyRecruitment: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<VerificationReport>("/verify/recruitment", { method: "POST", body: form });
  },
  reports: () => request<ReportSummary[]>("/reports?limit=100"),
  report: (id: string) => request<VerificationReport>(`/reports/${encodeURIComponent(id)}`),
  modelStatus: () => request<ModelStatus>("/models/status"),
  approvedReferences: () => request<ReferenceRecord[]>("/references"),
  referenceQueue: (key: string) => request<ReferenceRecord[]>("/references/review-queue", {
    headers: { Authorization: `Bearer ${key}` },
  }),
  ingestReference: (key: string, file: File, metadata: Record<string, unknown>) => {
    const form = new FormData();
    form.append("file", file);
    form.append("metadata", JSON.stringify(metadata));
    return request<ReferenceRecord>("/references/ingest", {
      method: "POST",
      headers: { Authorization: `Bearer ${key}` },
      body: form,
    });
  },
  approveReference: (key: string, versionId: string, reviewNotes: string) =>
    request<ReferenceRecord & { indexed_chunks: number }>(`/references/versions/${encodeURIComponent(versionId)}/approve`, {
      method: "POST",
      headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
      body: JSON.stringify({ source_reviewed: true, public_access_confirmed: true, review_notes: reviewNotes }),
    }),
  referenceVersions: (key: string, referenceId: string) =>
    request<ReferenceRecord[]>(`/references/${encodeURIComponent(referenceId)}/versions`, {
      headers: { Authorization: `Bearer ${key}` },
    }),
  pendingReferenceDocument: (key: string, versionId: string) =>
    requestBlob(`/references/versions/${encodeURIComponent(versionId)}/review-document`, key),
  sourceDocumentUrl: (versionId: string) =>
    `${API_BASE}/references/versions/${encodeURIComponent(versionId)}/document`,
  searchReferences: (query: string, topK = 5) =>
    request<{ results: Array<Record<string, unknown>>; retrieval_status: ModelStatus["embedding"] }>("/references/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, top_k: topK }),
    }),
  verifyClaim: (claim: string, referenceId?: string) =>
    request<Record<string, unknown>>("/claims/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ claim, reference_id: referenceId }),
    }),
};
