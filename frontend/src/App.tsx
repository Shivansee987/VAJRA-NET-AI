import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { MotionConfig } from "framer-motion";
import { Link, Route, Routes, useNavigate, useParams } from "react-router-dom";
import {
  Activity, ArrowRight, Clock3, Cpu, FileCheck2, FileText, Fingerprint,
  Globe2, Radar, ShieldAlert, ShieldCheck, UploadCloud,
} from "lucide-react";
import { api } from "./api";
import { AnalyticsPage, NewsVerificationPage, UnifiedReportsPage, WebsiteRiskPage } from "./AnalysisPages";
import {
  AppShell, ButtonLink, DefenceHeader, DefenceSidebar, DownloadLink, EmptyState,
  ErrorMessage, EvidenceCard, FileName, Loading, MetricCard, PageHeading, Panel,
  StatusBadge, StatusLegend, useDefenceTheme,
} from "./components";
import { DefenceLandscape, RadarGridOverlay, VerificationProtocol } from "./components/DefenceUI";
import ReferenceReview from "./ReferenceReview";
import NewsReview from "./NewsReview";
import type { AnalysisHistoryRecord, AnalysisSummary, ModelStatus, ReferenceRecord, VerificationReport, Verdict } from "./types";

const DashboardChart = lazy(() => import("./DashboardChart"));
const verdicts: Verdict[] = ["Supported by Official Evidence", "Discrepancy Detected", "Insufficient Evidence"];

function modelStatusLabel(status: string) {
  if (status === "loaded" || status === "ready") return "AI Model Active";
  if (status === "lexical_fallback") return "Fallback Mode";
  if (status === "unavailable") return "Model Unavailable";
  return "Model Not Yet Loaded";
}

const journeySteps = [
  {
    step: "STEP 01",
    title: "Upload / Enter Claim",
    detail: "Accept PDF notices, URL targets, or public claim text.",
    tag: "PDF · URL · TEXT",
    to: "/recruitment",
  },
  {
    step: "STEP 02",
    title: "Analyze & Compare",
    detail: "Cross-check against curator-approved evidence sources only.",
    tag: "APPROVED SOURCES",
    to: "/news",
  },
  {
    step: "STEP 03",
    title: "Evidence & Explanation",
    detail: "Inspect exact citations, discrepancies, and SHA-256 details.",
    tag: "CITATIONS · TRACE",
    to: "/reports",
  },
  {
    step: "STEP 04",
    title: "Clear Outcome",
    detail: "Verified, Not Verified, or explicit Insufficient Evidence.",
    tag: "AUDIT VERDICT",
    to: "/dashboard",
  },
];

function Landing() {
  const [theme, toggleTheme] = useDefenceTheme();
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <DefenceHeader
        theme={theme}
        onToggleTheme={toggleTheme}
        mobileOpen={mobileOpen}
        onToggleMobile={() => setMobileOpen((open) => !open)}
      />
      <DefenceSidebar mobileOpen={mobileOpen} onCloseMobile={() => setMobileOpen(false)} />

      <div className="lg:pl-[78px]">
        <section className="relative overflow-hidden pb-36 sm:pb-44 lg:pb-52">
          <RadarGridOverlay />
          <DefenceLandscape theme={theme} />

          <div className="relative z-10 mx-auto grid max-w-7xl items-start gap-10 px-5 pt-10 sm:px-8 lg:grid-cols-[1.08fr_.92fr] lg:px-10 lg:pt-14">
            <div className="pt-2">
              <div className="mb-5 inline-flex items-center gap-2 rounded-md border border-line bg-panel px-3 py-1.5 font-mono text-[10px] font-semibold tracking-[0.16em] text-[var(--accent-primary)]">
                <span className="h-1.5 w-1.5 rounded-full bg-[var(--radar-green)]" />
                VERDANT &amp; EDITORIAL INTELLIGENCE
              </div>

              <h1 className="max-w-2xl text-3xl font-bold leading-[1.12] tracking-tight text-[var(--text-primary)] sm:text-5xl lg:text-[52px]">
                Trust starts with what can be{" "}
                <span className="text-[var(--accent-primary)]">verified.</span>
              </h1>

              <p className="mt-5 max-w-xl text-sm leading-7 text-[var(--text-muted)] sm:text-base">
                Analyze recruitment notices, inspect suspicious URLs, and cross-check public claims against
                human-approved evidence with exact citations and explicit uncertainty.
              </p>

              <div className="mt-7 flex flex-wrap gap-3">
                <Link
                  to="/recruitment"
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-cta px-4 py-2.5 text-xs font-semibold text-[var(--accent-cta-text)] transition hover:opacity-90"
                >
                  <ShieldCheck size={15} />
                  Verify a document
                </Link>
                <ButtonLink to="/dashboard" secondary>
                  Open intelligence dashboard
                </ButtonLink>
              </div>

              <div className="mt-6 inline-flex items-center gap-2 rounded-lg border border-line bg-panel/90 px-3.5 py-2 text-xs text-[var(--text-muted)]">
                <ShieldAlert size={14} className="shrink-0 text-[var(--status-warning)]" />
                <span>No approved source, no verified claim. Unreviewed or missing evidence always stays explicit.</span>
              </div>
            </div>

            <div>
              <VerificationProtocol />
            </div>
          </div>
        </section>

        <section className="relative z-10 border-t border-line bg-[var(--bg-secondary)]">
          <div className="mx-auto max-w-7xl px-5 py-10 sm:px-8 lg:px-10">
            <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
              <div>
                <p className="eyebrow mb-1">DEFENCE VERIFICATION WORKFLOW</p>
                <h2 className="text-lg font-semibold text-[var(--text-primary)] sm:text-xl">
                  Four-stage evidence pipeline
                </h2>
              </div>
              <span className="font-mono text-[10px] tracking-wider text-[var(--text-muted)]">
                CURATOR-GOVERNED · ZERO FABRICATION
              </span>
            </div>

            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
              {journeySteps.map((item, idx) => (
                <div key={item.step} className="relative flex">
                  <Link
                    to={item.to}
                    className="tactical-panel tactical-panel-interactive flex w-full flex-col justify-between p-4"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[10px] font-semibold tracking-wider text-[var(--accent-primary)]">
                          {item.step}
                        </span>
                        <span className="rounded border border-line bg-[var(--bg-inset)] px-2 py-0.5 font-mono text-[9px] text-[var(--text-muted)]">
                          {item.tag}
                        </span>
                      </div>
                      <h3 className="mt-3 text-sm font-semibold text-[var(--text-primary)]">{item.title}</h3>
                      <p className="mt-1.5 text-xs leading-5 text-[var(--text-muted)]">{item.detail}</p>
                    </div>
                    <div className="mt-4 flex items-center justify-between border-t border-line pt-2.5 text-[11px] font-medium text-[var(--accent-primary)]">
                      <span>Open module</span>
                      <ArrowRight size={13} />
                    </div>
                  </Link>
                  {idx < journeySteps.length - 1 && (
                    <span
                      aria-hidden="true"
                      className="hidden lg:absolute lg:-right-3 lg:top-1/2 lg:z-10 lg:grid lg:h-6 lg:w-6 lg:-translate-y-1/2 lg:place-items-center lg:rounded-full lg:border lg:border-line lg:bg-panel lg:text-[var(--accent-primary)]"
                    >
                      <ArrowRight size={12} />
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>
        </section>

        <footer className="border-t border-line bg-[var(--bg-canvas)]">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-5 py-5 text-[11px] text-[var(--text-muted)] sm:px-8 lg:px-10">
            <span>VAJRA-NET AI · Indian Defence Intelligence Command Centre</span>
            <span>Verify Intelligence. Detect Deception. Build Trust.</span>
          </div>
        </footer>
      </div>
    </div>
  );
}

function Dashboard() {
  const [approvedReferences, setApprovedReferences] = useState<ReferenceRecord[] | null>(null);
  const [models, setModels] = useState<ModelStatus | null>(null);
  const [analytics, setAnalytics] = useState<AnalysisSummary | null>(null);
  const [history, setHistory] = useState<AnalysisHistoryRecord[] | null>(null);
  const [error, setError] = useState("");
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);

  useEffect(() => {
    api.health().then(() => setApiOnline(true)).catch((reason: Error) => { setApiOnline(false); setError(reason.message); });
    api.approvedReferences().then(setApprovedReferences).catch((reason: Error) => setError(reason.message));
    api.modelStatus().then(setModels).catch((reason: Error) => setError(reason.message));
    api.analyticsSummary().then(setAnalytics).catch((reason: Error) => setError(reason.message));
    api.analysisHistory().then(setHistory).catch((reason: Error) => setError(reason.message));
  }, []);

  const chartData = useMemo(() => {
    if (!analytics) return [];
    return [
      { name: "Supported", reports: (analytics.recruitment.by_verdict[verdicts[0]] ?? 0) + (analytics.news_verification.by_verdict["Supported by Evidence"] ?? 0), fill: "var(--status-success)" },
      { name: "Discrepancy", reports: analytics.recruitment.by_verdict[verdicts[1]] ?? 0, fill: "var(--status-danger)" },
      { name: "Contradicted", reports: analytics.news_verification.by_verdict["Contradicted by Evidence"] ?? 0, fill: "var(--status-danger)" },
      { name: "Human review", reports: analytics.news_verification.by_verdict["Human Review Required"] ?? 0, fill: "var(--accent-primary)" },
      { name: "High risk", reports: analytics.website_risk.by_category["High Risk"] ?? 0, fill: "var(--status-danger)" },
      { name: "Elevated risk", reports: analytics.website_risk.by_category["Elevated Risk"] ?? 0, fill: "var(--status-warning)" },
      { name: "Low risk", reports: analytics.website_risk.by_category["Low Observed Risk"] ?? 0, fill: "var(--status-success)" },
      { name: "Insufficient", reports: (analytics.recruitment.by_verdict[verdicts[2]] ?? 0) + (analytics.news_verification.by_verdict["Insufficient Evidence"] ?? 0) + (analytics.website_risk.by_category["Insufficient Information"] ?? 0), fill: "var(--status-warning)" },
    ];
  }, [analytics]);

  const pendingTotal = analytics
    ? analytics.news_sources.pending_review +
      analytics.news_sources.pending_claim_reviews +
      (analytics.news_sources.pending_discovery_candidates ?? 0)
    : 0;

  return (
    <>
      <PageHeading
        eyebrow="INTELLIGENCE OVERVIEW"
        title="Command dashboard"
        description="Real-time telemetry from persisted verification reports, approved evidence catalogs, and human-review queues."
        action={
          <ButtonLink to="/recruitment">
            <UploadCloud size={15} /> Analyze document
          </ButtonLink>
        }
      />

      {error && <div className="mb-5"><ErrorMessage>{error}</ErrorMessage></div>}

      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-panel px-4 py-2.5 text-xs">
        <div className="flex flex-wrap items-center gap-3 text-[var(--text-muted)]">
          <span className="inline-flex items-center gap-2 font-mono text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
            <span
              className={`h-2 w-2 rounded-full ${
                apiOnline ? "bg-[var(--status-success)]" : apiOnline === false ? "bg-danger" : "bg-[var(--status-warning)]"
              }`}
            />
            API {apiOnline ? "ONLINE" : apiOnline === false ? "OFFLINE" : "CHECKING"}
          </span>
          <span>·</span>
          <span>Live database telemetry only</span>
        </div>
        {analytics && (
          <Link
            to="/news-review"
            className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 font-mono text-[10px] font-semibold uppercase tracking-wider transition ${
              pendingTotal > 0 ? "status-insufficient" : "status-supported"
            }`}
          >
            <Clock3 size={12} />
            {pendingTotal > 0 ? `${pendingTotal} pending human review` : "Review queue clear"}
          </Link>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Total submissions"
          value={analytics ? String(analytics.total_submissions) : "—"}
          note="All persisted analysis modules"
          icon={FileText}
          tone="cyan"
        />
        <MetricCard
          label="Website risk checks"
          value={analytics ? String(analytics.website_risk.total) : "—"}
          note="Offline URL assessments"
          icon={Globe2}
          tone="mint"
        />
        <MetricCard
          label="News claim checks"
          value={analytics ? String(analytics.news_verification.total) : "—"}
          note="Approved-source comparisons"
          icon={Activity}
          tone="astra"
        />
        <MetricCard
          label="Approved references"
          value={approvedReferences ? String(approvedReferences.length) : "—"}
          note="Human-reviewed searchable versions"
          icon={FileCheck2}
          tone="mint"
        />
      </div>

      {analytics && (
        <Panel className="mt-5 flex flex-wrap items-center justify-between gap-4 p-5">
          <div>
            <p className="eyebrow mb-1">EVIDENCE COVERAGE &amp; HUMAN REVIEW</p>
            <p className="text-sm font-medium text-[var(--text-primary)]">
              {analytics.news_sources.approved} approved article record(s) ·{" "}
              {Object.entries(analytics.news_sources.by_source_type)
                .map(([type, count]) => `${type.replaceAll("_", " ")} (${count})`)
                .join(" · ") || "No approved article sources"}
            </p>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              {analytics.news_sources.pending_review} pending source(s) ·{" "}
              {analytics.news_sources.pending_claim_reviews} pending claim review(s) ·{" "}
              {analytics.news_sources.pending_discovery_candidates ?? 0} discovery candidate(s)
            </p>
          </div>
          <Link
            to="/news-review"
            className="inline-flex items-center gap-2 rounded-lg border border-line bg-nav px-3.5 py-2 text-xs font-semibold text-[var(--accent-primary)] transition hover:border-line-active"
          >
            <ShieldCheck size={14} /> Open review queue
          </Link>
        </Panel>
      )}

      <Panel className="mt-5 p-5 sm:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-sm font-semibold text-[var(--text-primary)]">AI inference pipeline status</p>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              Unavailable pretrained weights are never represented as completed model inference.
            </p>
          </div>
          <Cpu size={17} className="text-[var(--accent-primary)]" />
        </div>
        {models ? (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {[
              ["Embeddings", models.embedding.status, models.embedding.implementation],
              ["NLI", models.nli.status, models.nli.model],
              ["Named entities", models.ner.status, models.ner.model],
              ["Explanations", models.explanation.status, models.explanation.method],
            ].map(([label, status, detail]) => (
              <div key={label} className="rounded-lg border border-line bg-[var(--bg-inset)] p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs font-semibold text-[var(--text-primary)]">{label}</p>
                  <span
                    className={`rounded px-2 py-0.5 font-mono text-[9px] font-semibold ${
                      status === "loaded" || status === "ready"
                        ? "status-supported"
                        : status === "unavailable"
                          ? "status-discrepancy"
                          : "status-insufficient"
                    }`}
                  >
                    {modelStatusLabel(status)}
                  </span>
                </div>
                <p className="mt-2 break-words text-[11px] leading-4 text-[var(--text-muted)]">{detail}</p>
              </div>
            ))}
          </div>
        ) : (
          <Loading label="Checking local model state…" />
        )}
      </Panel>

      <div className="mt-5 grid gap-5 xl:grid-cols-[1.1fr_.9fr]">
        <Panel className="p-5 sm:p-6">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-sm font-semibold text-[var(--text-primary)]">Verification outcomes</p>
              <p className="mt-1 text-xs text-[var(--text-muted)]">Aggregated counts from saved analysis reports</p>
            </div>
            <Activity size={17} className="text-[var(--accent-primary)]" />
          </div>
          {analytics ? (
            analytics.total_submissions ? (
              <div className="mt-6 h-[220px]">
                <Suspense fallback={<Loading label="Loading analytics…" />}>
                  <DashboardChart data={chartData} />
                </Suspense>
              </div>
            ) : (
              <EmptyState
                icon={Radar}
                title="No verification data yet"
                detail="Complete an analysis to populate this chart with actual database records."
                action={
                  <ButtonLink to="/recruitment">
                    Start an analysis <ArrowRight size={13} />
                  </ButtonLink>
                }
              />
            )
          ) : (
            <Loading />
          )}
        </Panel>

        <Panel className="p-5 sm:p-6">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-sm font-semibold text-[var(--text-primary)]">Recent verification activity</p>
              <p className="mt-1 text-xs text-[var(--text-muted)]">Persisted records in your configured database</p>
            </div>
            <Clock3 size={17} className="text-[var(--text-muted)]" />
          </div>
          {!history ? (
            <Loading />
          ) : history.length ? (
            <div className="mt-4 divide-y divide-line">
              {history.slice(0, 5).map((item) => (
                <Link
                  key={`${item.kind}-${item.id}`}
                  to={item.kind === "recruitment" ? `/reports/${item.id}` : "/reports"}
                  className="flex items-center justify-between gap-3 py-3 transition hover:opacity-80"
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium text-[var(--text-primary)]">{item.title}</p>
                    <p className="mt-1 truncate text-[11px] text-[var(--text-muted)]">
                      {item.kind} · {item.detail} · {new Date(item.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <span className="shrink-0 rounded border border-line bg-[var(--bg-inset)] px-2 py-0.5 font-mono text-[10px] text-[var(--text-secondary)]">
                    {item.status}
                  </span>
                </Link>
              ))}
            </div>
          ) : (
            <EmptyState title="History is empty" detail="Completed reports will appear here." />
          )}
        </Panel>
      </div>
    </>
  );
}

function Recruitment() {
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<VerificationReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setError("");
    setReport(null);
    setBusy(true);
    try {
      setReport(await api.verifyRecruitment(file));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not analyze the document.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="DOCUMENT ANALYSIS"
        title="Recruitment verification"
        description="Extract notice details and compare them only against human-approved public reference versions."
      />
      <div className="grid items-start gap-5 xl:grid-cols-[.82fr_1.18fr]">
        <Panel className="p-5 sm:p-6">
          <form onSubmit={submit}>
            <div className="mb-5">
              <p className="text-sm font-semibold text-[var(--text-primary)]">Upload notification PDF</p>
              <p className="mt-1 text-xs leading-5 text-[var(--text-muted)]">PDF only · Up to 10 MB · Maximum 100 pages</p>
            </div>
            <label
              htmlFor="document"
              className={`flex min-h-[210px] cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed px-5 text-center transition ${
                file
                  ? "border-[var(--border-active)] bg-[var(--bg-inset)]"
                  : "border-line bg-[var(--bg-inset)] hover:border-line-active"
              }`}
            >
              <span className="grid h-11 w-11 place-items-center rounded-lg border border-line bg-panel text-[var(--accent-primary)]">
                <UploadCloud size={20} />
              </span>
              <span className="mt-4 text-sm font-medium text-[var(--text-primary)]">
                {file ? "Document selected" : "Choose a PDF to analyze"}
              </span>
              <span className="mt-1.5 max-w-full truncate text-xs text-[var(--text-muted)]">
                {file ? file.name : "Browse files from your device"}
              </span>
              <input
                id="document"
                type="file"
                accept="application/pdf,.pdf"
                className="sr-only"
                onChange={(event) => {
                  setFile(event.target.files?.[0] ?? null);
                  setReport(null);
                  setError("");
                }}
              />
            </label>
            {file && (
              <div className="mt-3 flex items-center justify-between rounded-lg border border-line bg-[var(--bg-inset)] px-3 py-2 text-xs text-[var(--text-secondary)]">
                <FileName>{file.name}</FileName>
                <span className="shrink-0 font-mono text-[11px]">{(file.size / 1024 / 1024).toFixed(2)} MB</span>
              </div>
            )}
            {error && <div className="mt-4"><ErrorMessage>{error}</ErrorMessage></div>}
            <button
              disabled={!file || busy}
              className="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-cta px-4 py-2.5 text-xs font-semibold text-[var(--accent-cta-text)] transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45"
            >
              {busy ? (
                <>
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-current/25 border-t-current" />
                  Analyzing document…
                </>
              ) : (
                <>
                  <FileCheck2 size={15} />
                  Extract &amp; compare evidence
                </>
              )}
            </button>
            <p className="mt-4 text-[11px] leading-5 text-[var(--text-muted)]">
              Only PDFs are accepted. Embedded links are never fetched. Pending or unreviewed sources are excluded.
            </p>
          </form>
        </Panel>
        <div>
          {report ? (
            <ReportResult report={report} />
          ) : busy ? (
            <Panel>
              <Loading label="Extracting PDF text and checking available references…" />
            </Panel>
          ) : (
            <Panel>
              <EmptyState
                icon={Fingerprint}
                title="Your evidence report appears here"
                detail="The result lists extracted fields, source citations, discrepancies, and evidence gaps after analysis."
              />
            </Panel>
          )}
        </div>
      </div>
    </>
  );
}

function ReportResult({ report }: { report: VerificationReport }) {
  const details = [
    ["Organization", report.extracted.organization],
    ["Recruitment title", report.extracted.recruitment_title],
    ["Notification number", report.extracted.notification_number],
  ] as const;
  return (
    <div className="space-y-4">
      <Panel className="p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="eyebrow mb-2">VERIFICATION RESULT</p>
            <p className="text-sm font-semibold text-[var(--text-primary)]">{report.filename}</p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <DownloadLink
              href={`data:application/json;charset=utf-8,${encodeURIComponent(JSON.stringify(report, null, 2))}`}
              filename={`vajra-report-${report.id}.json`}
            >
              Download JSON
            </DownloadLink>
            <StatusBadge verdict={report.verdict} />
          </div>
        </div>
        <p className="mt-3 text-xs leading-5 text-[var(--text-secondary)]">{report.explanation}</p>
        <p className="mt-2 text-xs leading-5 text-[var(--text-muted)]">{report.disclaimer}</p>
        <div className="mt-4 grid gap-2 sm:grid-cols-3">
          {details.map(([label, value]) => (
            <div key={label} className="rounded-lg border border-line bg-[var(--bg-inset)] p-3">
              <p className="font-mono text-[10px] uppercase tracking-wider text-[var(--text-muted)]">{label}</p>
              <p className="mt-1 break-words text-xs font-medium text-[var(--text-primary)]">{value || "Not extracted"}</p>
            </div>
          ))}
        </div>
        <div className="mt-4 flex flex-wrap gap-3 font-mono text-[10px] text-[var(--text-muted)]">
          <span>{report.metadata.pages_analyzed} page(s)</span>
          <span>·</span>
          <span>{report.metadata.ocr_used ? "OCR used" : "Text layer extracted"}</span>
          <span>·</span>
          <span>{report.metadata.matched_reference_count} approved reference match(es)</span>
          <span>·</span>
          <span>Retrieval: {report.metadata.retrieval_method ?? "legacy report"}</span>
          <span>·</span>
          <span>NLI: {report.metadata.nli_model_status ?? "not reported"}</span>
        </div>
      </Panel>

      {report.extraction_confidence && (
        <Panel className="p-5 sm:p-6">
          <p className="text-sm font-semibold text-[var(--text-primary)]">Extraction coverage</p>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Rule and NER scores are uncalibrated raw signals; the platform does not invent confidence percentages.
          </p>
          <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {Object.entries(report.extraction_confidence).map(([field, detail]) => (
              <div key={field} className="flex items-center justify-between gap-3 rounded-lg border border-line bg-[var(--bg-inset)] px-3 py-2">
                <span className="text-xs text-[var(--text-secondary)]">{field.replaceAll("_", " ")}</span>
                <span className={`font-mono text-[10px] ${detail.status === "extracted" ? "text-[var(--status-success)]" : "text-[var(--status-warning)]"}`}>
                  {detail.status === "extracted" ? "Detected" : "Missing"}
                </span>
              </div>
            ))}
          </div>
          {!!report.named_entities?.length && (
            <div className="mt-4 border-t border-line pt-3">
              <p className="font-mono text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
                NER suggestions · not used for verdict
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {report.named_entities.map((entity, index) => (
                  <span key={`${entity.text}-${index}`} className="rounded border border-line px-2.5 py-1 text-[10px] text-[var(--text-muted)]">
                    {entity.entity}: {entity.text} · raw {entity.score.toFixed(2)}
                  </span>
                ))}
              </div>
            </div>
          )}
        </Panel>
      )}

      <Panel className="p-5 sm:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm font-semibold text-[var(--text-primary)]">Field-by-field evidence</p>
          <StatusLegend />
        </div>
        {report.evidence.length ? (
          <div className="space-y-3">
            {report.evidence.map((item, index) => (
              <EvidenceCard key={`${item.field}-${index}`} item={item} />
            ))}
          </div>
        ) : (
          <div className="status-insufficient rounded-lg border p-4">
            <p className="text-xs font-semibold">Insufficient Evidence</p>
            <p className="mt-1 text-xs leading-5 text-[var(--text-muted)]">
              No matching record was found in the local reference catalog. This is neither a confirmation nor a rejection.
            </p>
          </div>
        )}
        {report.references_consulted.length > 0 && (
          <p className="mt-4 text-[11px] text-[var(--text-muted)]">
            Catalog records consulted: {report.references_consulted.map((item) => item.title).join(", ")}
          </p>
        )}
      </Panel>
    </div>
  );
}

function ReportDetail() {
  const { id = "" } = useParams();
  const [report, setReport] = useState<VerificationReport | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api.report(id).then(setReport).catch((reason: Error) => setError(reason.message));
  }, [id]);
  return (
    <>
      {error && <ErrorMessage>{error}</ErrorMessage>}
      {report ? (
        <>
          <PageHeading
            eyebrow="SAVED REPORT"
            title={report.extracted.recruitment_title || report.filename}
            description={`${report.filename} · ${new Date(report.created_at).toLocaleString()}`}
            action={<StatusBadge verdict={report.verdict} />}
          />
          <ReportResult report={report} />
        </>
      ) : (
        !error && <Loading label="Loading saved report…" />
      )}
    </>
  );
}

function About() {
  const cards = [
    {
      icon: FileCheck2,
      title: "Reference governance",
      text: "Reference uploads begin pending. Only human-approved, versioned public documents are searchable and eligible as verification evidence.",
    },
    {
      icon: ShieldCheck,
      title: "Evidence policy",
      text: "Exact field conflicts are explicit; NLI cannot override direct field comparisons. Semantic similarity ranks passages but never proves authenticity.",
    },
    {
      icon: Globe2,
      title: "Privacy & safety",
      text: "Recruitment uploads are processed in memory and not retained as files. Reference URLs are checked for HTTPS and private-host safety without fetching.",
    },
  ];
  return (
    <>
      <PageHeading
        eyebrow="PLATFORM & POLICY"
        title="About VAJRA-NET AI"
        description="Evidence verification architecture, governance rules, and model transparency."
      />
      <div className="grid gap-4 lg:grid-cols-3">
        {cards.map(({ icon: Icon, title, text }) => (
          <Panel key={title} className="p-5">
            <span className="grid h-9 w-9 place-items-center rounded-lg border border-line bg-[var(--bg-inset)] text-[var(--accent-primary)]">
              <Icon size={17} />
            </span>
            <h2 className="mt-4 text-sm font-semibold text-[var(--text-primary)]">{title}</h2>
            <p className="mt-2 text-xs leading-6 text-[var(--text-muted)]">{text}</p>
          </Panel>
        ))}
      </div>
      <Panel className="mt-5 p-5 sm:p-6">
        <p className="text-sm font-semibold text-[var(--text-primary)]">Model &amp; operational transparency</p>
        <ul className="mt-4 space-y-3 text-xs leading-5 text-[var(--text-muted)]">
          {[
            "Sentence Transformers, NER, and pretrained NLI weights are optional and load only from the local model cache. Their absence is shown explicitly.",
            "Without embedding weights, a lexical fallback ranks passages but is not contextual semantic retrieval. Without NLI weights, unresolved claims stay insufficient.",
            "Source URL checks enforce HTTPS and block private/local IP targets, but curator review remains required to verify official provenance.",
            "VAJRA-NET AI is an independent intelligence verification platform and is not affiliated with or endorsed by any external authority.",
          ].map((item) => (
            <li key={item} className="flex gap-2.5">
              <span className="text-[var(--accent-primary)]">—</span>
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </Panel>
    </>
  );
}

function NotFound() {
  return (
    <Panel>
      <EmptyState
        icon={Globe2}
        title="Page not found"
        detail="This workspace route does not exist."
        action={<ButtonLink to="/dashboard">Return to dashboard</ButtonLink>}
      />
    </Panel>
  );
}

export default function App() {
  const navigate = useNavigate();
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        const tag = (event.target as HTMLElement | null)?.tagName;
        if (tag !== "INPUT" && tag !== "TEXTAREA" && tag !== "SELECT") {
          navigate("/dashboard");
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navigate]);

  return (
    <MotionConfig reducedMotion="user">
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/dashboard" element={<AppShell><Dashboard /></AppShell>} />
        <Route path="/recruitment" element={<AppShell><Recruitment /></AppShell>} />
        <Route path="/website-risk" element={<AppShell><WebsiteRiskPage /></AppShell>} />
        <Route path="/news" element={<AppShell><NewsVerificationPage /></AppShell>} />
        <Route path="/analytics" element={<AppShell><AnalyticsPage /></AppShell>} />
        <Route path="/references" element={<AppShell><ReferenceReview /></AppShell>} />
        <Route path="/news-review" element={<AppShell><NewsReview /></AppShell>} />
        <Route path="/reports" element={<AppShell><UnifiedReportsPage /></AppShell>} />
        <Route path="/reports/:id" element={<AppShell><ReportDetail /></AppShell>} />
        <Route path="/about" element={<AppShell><About /></AppShell>} />
        <Route path="*" element={<AppShell><NotFound /></AppShell>} />
      </Routes>
    </MotionConfig>
  );
}
