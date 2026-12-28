import type { ReportSummary, VerificationReport } from "./types";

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

export const api = {
  health: () => request<{ status: string; database: string }>("/health"),
  verifyRecruitment: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<VerificationReport>("/verify/recruitment", { method: "POST", body: form });
  },
  reports: () => request<ReportSummary[]>("/reports?limit=100"),
  report: (id: string) => request<VerificationReport>(`/reports/${encodeURIComponent(id)}`),
};
