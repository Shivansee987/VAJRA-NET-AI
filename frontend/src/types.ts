export type Verdict =
  | "Supported by Official Evidence"
  | "Discrepancy Detected"
  | "Insufficient Evidence";

export interface Citation {
  reference_id: string;
  title: string;
  authority: string;
  source_url: string;
  reviewed_at: string;
}

export interface EvidenceItem {
  field: string;
  label: string;
  status: "supported" | "discrepancy" | "insufficient";
  submitted_values: string[];
  reference_values: string[];
  citation: Citation | null;
  explanation: string;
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
  metadata: {
    pages_analyzed: number;
    ocr_used: boolean;
    catalog_entries_available: number;
    matched_reference_count: number;
  };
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
