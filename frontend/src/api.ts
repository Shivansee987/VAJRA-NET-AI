import type {
  AnalysisHistoryRecord, AnalysisSummary, AuditHistoryEntry, ModelStatus, NewsDiscoveryCandidate,
  NewsReportClaimReview, NewsVerificationReport, ReferenceRecord, NewsArticle, NewsFeed,
  NewsReviewQueueItem, ReportSummary, VerificationReport, WebsiteRiskReport,
} from "./types";

const defaultApiBase = import.meta.env.DEV ? "http://127.0.0.1:8000/api" : "/api";
const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? defaultApiBase).replace(/\/$/, "");

const DEFAULT_TIMEOUT_MS = 15_000;
const AI_TIMEOUT_MS = 90_000;

async function request<T>(path: string, init?: RequestInit, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, signal: controller.signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error(
        `Request timed out after ${Math.round(timeoutMs / 1000)} seconds. If local AI models are warming up, please retry.`,
      );
    }
    throw new Error("Cannot reach the VAJRA-NET API. Check that the backend is running.");
  } finally {
    window.clearTimeout(timer);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? `Request failed (${response.status}).`);
  }
  return response.json() as Promise<T>;
}

async function requestBlob(path: string, key: string, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<Blob> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: { Authorization: `Bearer ${key}` },
      signal: controller.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error(`Document request timed out after ${Math.round(timeoutMs / 1000)} seconds.`);
    }
    throw new Error("Cannot reach the VAJRA-NET API. Check that the backend is running.");
  } finally {
    window.clearTimeout(timer);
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
    return request<VerificationReport>("/verify/recruitment", { method: "POST", body: form }, AI_TIMEOUT_MS);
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
  analyzeWebsite: (url: string) =>
    request<WebsiteRiskReport>("/website-risk/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    }),
  websiteRiskReports: () => request<Array<Pick<WebsiteRiskReport, "id" | "created_at" | "url_display" | "domain" | "risk_category" | "risk_score">>>("/website-risk/reports"),
  verifyNews: (text: string) =>
    request<NewsVerificationReport>("/news/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    }, AI_TIMEOUT_MS),
  newsReports: () => request<Array<Pick<NewsVerificationReport, "id" | "created_at" | "verdict"> & { preview: string }>>("/news/reports"),
  newsReport: (reportId: string) =>
    request<NewsVerificationReport>(`/news/reports/${encodeURIComponent(reportId)}`),
  newsReportReviews: (reportId: string) =>
    request<NewsReportClaimReview[]>(`/news/reports/${encodeURIComponent(reportId)}/reviews`),
  requestNewsReview: (reportId: string, claimIndex: number) =>
    request<{ id: string; review_status: string }>(`/news/reports/${encodeURIComponent(reportId)}/review-request`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ claim_index: claimIndex }),
    }),
  newsArticleQueue: (key: string) => request<NewsArticle[]>("/news/articles/review-queue", {
    headers: { Authorization: `Bearer ${key}` },
  }),
  newsFeeds: (key: string) => request<NewsFeed[]>("/news/feeds", {
    headers: { Authorization: `Bearer ${key}` },
  }),
  approvedNewsArticles: () => request<NewsArticle[]>("/news/articles"),
  ingestNewsFeed: (key: string, feedId: string) =>
    request<{
      source_id: string;
      retrieved_items: number;
      discovery_items?: number;
      inserted: number;
      duplicates: number;
      pending_review: number;
      discovery_inserted?: number;
      discovery_duplicates?: number;
      skipped_missing_excerpt?: number;
      skipped_invalid_url?: number;
      skipped_incomplete?: number;
      warning?: string | null;
    }>(
      `/news/feeds/${encodeURIComponent(feedId)}/ingest`,
      { method: "POST", headers: { Authorization: `Bearer ${key}` } },
    ),
  newsDiscoveryQueue: (key: string) => request<NewsDiscoveryCandidate[]>("/news/discovery-queue", {
    headers: { Authorization: `Bearer ${key}` },
  }),
  enrichNewsDiscovery: (
    key: string,
    candidateId: string,
    payload: {
      content: string;
      title?: string;
      publication_timestamp?: string | null;
      source_type?: NewsArticle["source_type"];
      review_notes?: string;
    },
  ) => request<{ candidate: NewsDiscoveryCandidate; article: NewsArticle }>(
    `/news/discovery/${encodeURIComponent(candidateId)}/enrich`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  ),
  dismissNewsDiscovery: (key: string, candidateId: string, reviewNotes: string) =>
    request<NewsDiscoveryCandidate>(
      `/news/discovery/${encodeURIComponent(candidateId)}/dismiss`,
      {
        method: "POST",
        headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
        body: JSON.stringify({ review_notes: reviewNotes }),
      },
    ),
  ingestNewsArticle: (key: string, article: Record<string, unknown>) =>
    request<NewsArticle>("/news/articles", {
      method: "POST",
      headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
      body: JSON.stringify(article),
    }),
  decideNewsArticle: (
    key: string,
    articleId: string,
    decision: {
      decision: "approve" | "reject";
      source_type: NewsArticle["source_type"];
      correction_status: NewsArticle["correction_status"];
      source_reviewed: boolean;
      public_access_confirmed: boolean;
      review_notes: string;
    },
  ) => request<NewsArticle>(`/news/articles/${encodeURIComponent(articleId)}/decision`, {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify(decision),
  }),
  reReviewNewsArticle: (
    key: string,
    articleId: string,
    review: {
      source_type: NewsArticle["source_type"];
      correction_status: NewsArticle["correction_status"];
      source_reviewed: boolean;
      public_access_confirmed: boolean;
      review_notes: string;
    },
  ) => request<NewsArticle>(`/news/articles/${encodeURIComponent(articleId)}/re-review`, {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify(review),
  }),
  newsArticleHistory: (key: string, articleId: string) =>
    request<Array<{ action: string; created_at: string; details: Record<string, unknown> }>>(
      `/news/articles/${encodeURIComponent(articleId)}/history`,
      { headers: { Authorization: `Bearer ${key}` } },
    ),
  newsClaimReviewQueue: (key: string) => request<NewsReviewQueueItem[]>("/news/review-queue", {
    headers: { Authorization: `Bearer ${key}` },
  }),
  completedNewsClaimReviews: (key: string) => request<NewsReviewQueueItem[]>("/news/reviews/completed", {
    headers: { Authorization: `Bearer ${key}` },
  }),
  decideNewsClaimReview: (
    key: string,
    reviewId: string,
    decision: "supported" | "contradicted" | "insufficient" | "needs_more_evidence",
    reviewNotes: string,
  ) => request<Record<string, unknown>>(`/news/reviews/${encodeURIComponent(reviewId)}/decision`, {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify({ decision, review_notes: reviewNotes }),
  }),
  newsReviewHistory: (key: string, reviewId: string) =>
    request<AuditHistoryEntry[]>(
      `/news/reviews/${encodeURIComponent(reviewId)}/history`,
      { headers: { Authorization: `Bearer ${key}` } },
    ),
  analyticsSummary: () => request<AnalysisSummary>("/analytics/summary"),
  analysisHistory: (filters: { kind?: string; status?: string; search?: string } = {}) => {
    const query = new URLSearchParams();
    if (filters.kind && filters.kind !== "all") query.set("kind", filters.kind);
    if (filters.status) query.set("status", filters.status);
    if (filters.search) query.set("search", filters.search);
    const suffix = query.toString();
    return request<AnalysisHistoryRecord[]>(`/analytics/history${suffix ? `?${suffix}` : ""}`);
  },
  reportPdfUrl: (kind: AnalysisHistoryRecord["kind"], id: string) => {
    const paths = {
      recruitment: `/reports/${encodeURIComponent(id)}/pdf`,
      website: `/website-risk/reports/${encodeURIComponent(id)}/pdf`,
      news: `/news/reports/${encodeURIComponent(id)}/pdf`,
    };
    return `${API_BASE}${paths[kind]}`;
  },
};
