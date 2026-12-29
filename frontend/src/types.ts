export type Verdict =
  | "Supported by Official Evidence"
  | "Discrepancy Detected"
  | "Insufficient Evidence";

export interface Citation {
  reference_id?: string;
  reference_version_id?: string;
  chunk_id?: string;
  version?: number;
  title: string;
  authority: string;
  source_url: string;
  document_url?: string;
  document_sha256?: string;
  page_number?: number;
  snippet?: string;
  reviewed_at?: string;
  article_id?: string;
  source_type?: "official_reference" | "official_statement" | "independent_reporting" | "opinion" | "unverified_claim";
  published_at?: string | null;
  retrieved_at?: string | null;
  content_sha256?: string;
  correction_status?: "unknown" | "none_known" | "corrected" | "retracted";
  citation_type?: string;
  domain?: string;
}

export interface EvidenceItem {
  field: string;
  label: string;
  status: "supported" | "discrepancy" | "insufficient";
  submitted_values: string[];
  reference_values: string[];
  citation: Citation | null;
  explanation: string;
  retrieval_similarity?: number | null;
  nli_assessment?: {
    label: "supported" | "contradicted" | "insufficient";
    confidence: number | null;
    model: string;
    method: string;
    error_type?: string;
  };
}

export interface RecruitmentFields {
  organization: string | null;
  recruitment_title: string | null;
  notification_number: string | null;
  fields: Record<string, string[]>;
}

export interface VerificationReport {
  id: string;
  filename: string;
  created_at: string;
  verdict: Verdict;
  extracted: RecruitmentFields;
  evidence: EvidenceItem[];
  references_consulted: Citation[];
  extraction_confidence?: Record<string, {
    status: "extracted" | "missing";
    score: number | null;
    method: string;
  }>;
  missing_fields?: string[];
  named_entities?: Array<{
    text: string;
    entity: string;
    score: number;
    score_calibrated: false;
    method: string;
    used_for_verdict: false;
  }>;
  metadata: {
    pages_analyzed: number;
    ocr_used: boolean;
    catalog_entries_available?: number;
    approved_references_available?: number;
    matched_reference_count: number;
    retrieval_method?: string;
    nli_model_status?: string;
    ner_model_status?: string;
    explanation_method?: string;
  };
  explanation?: string;
  disclaimer: string;
}

export interface ReportSummary {
  id: string;
  filename: string;
  verdict: Verdict;
  organization: string | null;
  recruitment_title: string | null;
  notification_number: string | null;
  created_at: string;
}

export interface ReferenceRecord {
  id: string;
  reference_id: string;
  version: number;
  authority: string;
  organization: string | null;
  recruitment_title: string;
  notification_number: string;
  publication_date: string | null;
  application_start_date: string | null;
  application_deadline: string | null;
  eligibility_requirements: string | null;
  age_requirements: string | null;
  educational_qualifications: string | null;
  application_links: string[];
  source_url: string;
  document_sha256: string;
  review_status: "pending" | "approved" | "superseded" | "rejected";
  verification_timestamp: string | null;
  reviewed_by: string | null;
  review_notes: string | null;
  created_at: string;
}

export interface ModelStatus {
  embedding: { status: string; implementation: string; model: string; dimensions: number; error_type?: string };
  nli: { status: string; model: string; confidence_threshold?: number; error_type?: string };
  ner: { status: string; model: string; error_type?: string };
  explanation: { status: string; method: string; llm_used: boolean };
}

export interface WebsiteRiskReport {
  id: string;
  created_at: string;
  url_display: string;
  domain: string | null;
  risk_category: "Low Observed Risk" | "Elevated Risk" | "High Risk" | "Insufficient Information";
  risk_score: number | null;
  indicators: Array<{ code: string; label: string; detail: string; risk_points: number }>;
  features: Record<string, number>;
  classifier: {
    status: string;
    prediction: "phishing" | "legitimate" | null;
    score: number | null;
    score_calibrated: false;
    model?: string;
  };
  classifier_status: {
    status: string;
    method: string;
    dataset_name?: string;
    dataset_source?: string;
    dataset_sha256?: string;
    test_metrics?: Record<string, number>;
    reason?: string;
    error_type?: string;
    confidence_calibrated?: false;
  };
  explanation: string;
  recommendations: string[];
  disclaimer: string;
}

export interface NewsEvidence {
  status: "supported" | "contradicted" | "insufficient";
  assessment: {
    label: "supported" | "contradicted" | "insufficient";
    confidence: number | null;
    model: string;
    method: string;
    error_type?: string;
  };
  similarity: number;
  citation: Citation | null;
}

export interface NewsClaimAssessment {
  claim: string;
  verdict: "supported" | "contradicted" | "insufficient" | "human_review_required";
  evidence: NewsEvidence[];
  model_status: ModelStatus["nli"];
  retrieval_status: ModelStatus["embedding"];
  explanation: string;
  temporal_context?: {
    explicit_year_mentions: string[];
    evidence_publication_dates: string[];
    evidence_retrieval_dates: string[];
    note: string;
  } | null;
}

export interface NewsVerificationReport {
  id: string;
  created_at: string;
  analyzed_at: string;
  processing_ms?: number;
  verdict: "Supported by Evidence" | "Contradicted by Evidence" | "Insufficient Evidence" | "Human Review Required";
  submitted_text: string;
  claims: NewsClaimAssessment[];
  named_entities: Array<{ text: string; entity: string; score: number; score_calibrated: false; method: string; used_for_verdict: false }>;
  entity_model_status: ModelStatus["ner"];
  nli_model_status: ModelStatus["nli"];
  explanation: string;
  evidence_policy: string;
  disclaimer: string;
}

export interface NewsArticle {
  id: string;
  source_name: string;
  source_url: string;
  publication_timestamp: string | null;
  retrieval_timestamp: string;
  title: string;
  source_type: "official_statement" | "independent_reporting" | "opinion" | "unverified_claim";
  ingestion_method: "manual" | "rss" | "rss_discovery";
  content_hash: string;
  content: string;
  review_status: "pending" | "approved" | "rejected";
  correction_status: "unknown" | "none_known" | "corrected" | "retracted";
  review_notes: string | null;
  reviewed_at: string | null;
}

export interface NewsDiscoveryCandidate {
  id: string;
  feed_id: string;
  source_name: string;
  source_type: "official_statement" | "independent_reporting";
  source_url: string;
  title: string;
  discovery_hash: string;
  publication_timestamp: string | null;
  discovered_at: string;
  review_status: "pending" | "enriched" | "dismissed";
  evidence_article_id: string | null;
  reviewed_by: string | null;
  review_notes: string | null;
  reviewed_at: string | null;
}

export interface NewsFeed {
  id: string;
  name: string;
  url: string;
  source_type: "official_statement" | "independent_reporting";
  terms_url: string | null;
}

export interface AuditHistoryEntry {
  action: string;
  created_at: string;
  details: Record<string, unknown>;
}

export interface NewsReportClaimReview {
  id: string;
  claim_index: number;
  review_status: "pending" | "completed";
  reviewer_decision: "supported" | "contradicted" | "insufficient" | "needs_more_evidence" | null;
  created_at: string;
  reviewed_at: string | null;
}

export interface NewsReviewQueueItem {
  id: string;
  news_report_id: string;
  claim_index: number;
  claim_text: string;
  submitted_text: string | null;
  original_report_verdict?: NewsVerificationReport["verdict"] | null;
  automated_assessment: NewsClaimAssessment;
  review_status: "pending" | "completed";
  reviewer_decision?: "supported" | "contradicted" | "insufficient" | "needs_more_evidence" | null;
  reviewer_notes?: string | null;
  reviewed_by?: string | null;
  created_at?: string;
  reviewed_at?: string | null;
  audit_history?: AuditHistoryEntry[];
}

export interface AnalysisSummary {
  total_submissions: number;
  recruitment: { total: number; by_verdict: Record<string, number> };
  website_risk: { total: number; by_category: Record<string, number> };
  news_verification: { total: number; by_verdict: Record<string, number> };
  news_sources: {
    total: number;
    approved: number;
    pending_review: number;
    by_source_type: Record<string, number>;
    pending_claim_reviews: number;
    pending_discovery_candidates?: number;
  };
  approved_evidence_sources: { total: number; by_authority: Record<string, number> };
  models: { url_classifier: WebsiteRiskReport["classifier_status"]; nli: ModelStatus["nli"]; ner: ModelStatus["ner"] };
  generated_from_database: true;
}

export interface AnalysisHistoryRecord {
  id: string;
  kind: "recruitment" | "website" | "news";
  created_at: string;
  title: string;
  detail: string;
  status: string;
  pdf_url: string;
}
