export type Verdict =
  | "Supported by Official Evidence"
  | "Discrepancy Detected"
  | "Insufficient Evidence";

export interface Citation {
  reference_id: string;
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
