import { lazy, Suspense, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Activity, ArrowDownToLine, ExternalLink, FileText, Globe2, Search, ShieldAlert,
  ShieldCheck, TriangleAlert,
} from "lucide-react";
import { api } from "./api";
import { EmptyState, ErrorMessage, Loading, MetricCard, PageHeading, Panel } from "./components";
import type {
  AnalysisHistoryRecord, AnalysisSummary, NewsReportClaimReview, NewsVerificationReport,
  WebsiteRiskReport,
} from "./types";

const AnalyticsChart = lazy(() => import("./AnalyticsChart"));

const inputFieldClass =
  "w-full rounded-lg border border-line bg-[var(--bg-inset)] px-3 py-2 text-sm text-slate-200 placeholder:text-slate-500 focus:border-cta/60 focus:outline-none";

function RiskTone({ category }: { category: string }) {
  const tone = category === "High Risk"
    ? "border-danger/30 bg-danger/10 text-danger"
    : category === "Elevated Risk"
      ? "border-amber-astra/30 bg-amber-astra/10 text-amber-astra"
      : category === "Low Observed Risk"
        ? "border-mint/30 bg-mint/10 text-mint"
        : "border-line bg-white/[0.03] text-slate-300";
  return <span className={`inline-flex shrink-0 rounded-full border px-3 py-1 text-xs font-semibold ${tone}`}>{category}</span>;
}

function LocalModelBadge({ status }: { status: string }) {
  const active = status === "loaded";
  const unavailable = status === "unavailable";
  const fallback = status === "lexical_fallback";
  const notRun = status === "not_run";
  return (
    <span
      className={`rounded-full px-2.5 py-1 font-mono text-[10px] font-semibold ${
        active
          ? "bg-mint/10 text-mint"
          : unavailable
            ? "bg-danger/10 text-danger"
            : "bg-amber-astra/10 text-amber-astra"
      }`}
    >
      {active
        ? "AI Model Active"
        : unavailable
          ? "Model Unavailable"
          : fallback
            ? "Fallback Mode"
            : notRun
              ? "Not run for invalid URL"
              : "Model Not Yet Loaded"}
    </span>
  );
}

function WebsiteRiskResult({ report }: { report: WebsiteRiskReport }) {
  return (
    <div className="space-y-4">
      <Panel className="p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <p className="eyebrow mb-2">OFFLINE URL REVIEW</p>
            <p className="break-all text-sm font-semibold text-white">{report.url_display}</p>
            <p className="mt-1 text-xs text-slate-400">{report.domain ?? "Domain unavailable"}</p>
          </div>
          <RiskTone category={report.risk_category} />
        </div>
        <p className="mt-4 text-xs leading-5 text-slate-300">{report.explanation}</p>
        <p className="mt-2 font-mono text-[11px] text-slate-500">
          Rule score: {report.risk_score ?? "unavailable"} · signals do not determine site ownership or safety.
        </p>
        <a
          href={api.reportPdfUrl("website", report.id)}
          className="mt-4 inline-flex items-center gap-2 text-xs font-medium text-cyan hover:underline"
        >
          <ArrowDownToLine size={14} /> Download PDF report
        </a>
      </Panel>

      <Panel className="p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm font-semibold text-white">URL classifier</p>
            <p className="mt-1 text-xs text-slate-400">{report.classifier_status.method}</p>
          </div>
          <LocalModelBadge status={report.classifier.status} />
        </div>
        {report.classifier.status === "loaded" ? (
          <div className="mt-4 rounded-xl border border-line bg-white/[0.02] p-3.5 text-xs text-slate-300">
            Prediction: <span className="font-semibold text-white">{report.classifier.prediction}</span>
            {report.classifier.score !== null && (
              <span> · Raw model score {report.classifier.score.toFixed(3)} (not calibrated confidence)</span>
            )}
          </div>
        ) : (
          <p className="mt-4 text-xs leading-5 text-slate-400">
            {report.classifier_status.reason ?? "The local classifier artifact could not be loaded. Explainable URL rules remain active."}
          </p>
        )}
        {report.classifier_status.dataset_source && (
          <a
            className="mt-3 inline-flex items-center gap-1.5 text-[11px] text-cyan hover:underline"
            href={report.classifier_status.dataset_source}
            target="_blank"
            rel="noreferrer"
          >
            Dataset provenance <ExternalLink size={11} />
          </a>
        )}
        <p className="mt-3 text-[11px] leading-5 text-slate-500">
          The model was trained on a general public URL dataset, not specifically on defence recruitment domains.
        </p>
      </Panel>

      <Panel className="p-5 sm:p-6">
        <p className="text-sm font-semibold text-white">Observed indicators</p>
        {report.indicators.length ? (
          <div className="mt-4 space-y-2.5">
            {report.indicators.map((item, index) => (
              <div key={`${item.code}-${index}`} className="flex gap-3 rounded-xl border border-line bg-white/[0.02] p-3.5">
                <TriangleAlert
                  size={16}
                  className={item.risk_points ? "mt-0.5 shrink-0 text-amber-astra" : "mt-0.5 shrink-0 text-cyan"}
                />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap justify-between gap-2">
                    <p className="text-xs font-semibold text-slate-200">{item.label}</p>
                    <span className="font-mono text-[10px] text-slate-500">{item.risk_points} rule points</span>
                  </div>
                  <p className="mt-1 text-xs leading-5 text-slate-400">{item.detail}</p>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-3 text-xs text-slate-500">No configured indicators were observed.</p>
        )}
        {Object.keys(report.features).length > 0 && (
          <details className="mt-4 rounded-xl border border-line bg-black/10 p-3.5">
            <summary className="cursor-pointer text-xs font-medium text-slate-300">View extracted URL features</summary>
            <dl className="mt-3 grid gap-2 sm:grid-cols-2">
              {Object.entries(report.features).map(([name, value]) => (
                <div key={name} className="flex justify-between gap-3 text-[11px]">
                  <dt className="text-slate-500">{name.replaceAll("_", " ")}</dt>
                  <dd className="font-mono text-slate-300">{value}</dd>
                </div>
              ))}
            </dl>
          </details>
        )}
        <ul className="mt-4 space-y-2 border-t border-line pt-4">
          {report.recommendations.map((item) => (
            <li key={item} className="flex gap-2 text-xs leading-5 text-slate-400">
              <ShieldCheck size={15} className="mt-0.5 shrink-0 text-mint" />
              <span>{item}</span>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-[11px] leading-5 text-slate-500">{report.disclaimer}</p>
      </Panel>
    </div>
  );
}

export function WebsiteRiskPage() {
  const [url, setUrl] = useState("");
  const [report, setReport] = useState<WebsiteRiskReport | null>(null);
  const [recent, setRecent] = useState<Array<Pick<WebsiteRiskReport, "id" | "created_at" | "url_display" | "domain" | "risk_category" | "risk_score">> | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.websiteRiskReports().then(setRecent).catch((reason: Error) => setError(reason.message));
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setReport(null);
    try {
      const result = await api.analyzeWebsite(url);
      setReport(result);
      setRecent(await api.websiteRiskReports());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not analyze the submitted URL.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="OFFLINE URL ANALYSIS"
        title="Website risk analysis"
        description="Inspect URL structure and explainable phishing indicators locally without visiting the submitted website or making DNS requests."
      />
      <div className="grid items-start gap-5 xl:grid-cols-[.82fr_1.18fr]">
        <div className="space-y-4">
          <Panel className="p-5 sm:p-6">
            <form onSubmit={submit}>
              <label htmlFor="risk-url" className="text-sm font-semibold text-white">Website URL</label>
              <p className="mt-1 text-xs leading-5 text-slate-400">
                Enter an HTTP or HTTPS URL. Analysis is offline and never fetches the destination.
              </p>
              <input
                id="risk-url"
                required
                maxLength={2048}
                type="text"
                inputMode="url"
                value={url}
                onChange={(event) => setUrl(event.target.value)}
                placeholder="https://example.org/recruitment"
                className={`${inputFieldClass} mt-4`}
              />
              {error && <div className="mt-4"><ErrorMessage>{error}</ErrorMessage></div>}
              <button
                disabled={!url.trim() || busy}
                className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg bg-cta px-4 py-2.5 text-xs font-semibold text-[var(--accent-cta-text)] transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45"
              >
                {busy ? (
                  <>
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                    Analyzing locally…
                  </>
                ) : (
                  <>
                    <Globe2 size={15} /> Analyze URL features
                  </>
                )}
              </button>
            </form>
          </Panel>

          <Panel className="p-4">
            <p className="text-xs leading-5 text-slate-400">
              A low observed risk is not a safety guarantee. URL patterns alone cannot prove domain ownership or content.
            </p>
          </Panel>

          {recent && (
            <Panel className="p-5">
              <p className="text-sm font-semibold text-white">Recent URL checks</p>
              {recent.length ? (
                <div className="mt-3 divide-y divide-line">
                  {recent.slice(0, 5).map((item) => (
                    <div key={item.id} className="flex items-center justify-between gap-3 py-3">
                      <div className="min-w-0">
                        <p className="truncate text-xs font-medium text-slate-200">{item.url_display}</p>
                        <p className="mt-1 text-[11px] text-slate-500">{new Date(item.created_at).toLocaleString()}</p>
                      </div>
                      <RiskTone category={item.risk_category} />
                    </div>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-xs text-slate-500">No saved URL analyses yet.</p>
              )}
            </Panel>
          )}
        </div>

        <div>
          {report ? (
            <WebsiteRiskResult report={report} />
          ) : busy ? (
            <Panel>
              <Loading label="Extracting URL features; no website request is made…" />
            </Panel>
          ) : (
            <Panel>
              <EmptyState
                icon={ShieldAlert}
                title="Your URL report appears here"
                detail="The result separates explainable rule indicators from the optional machine-learning classifier."
              />
            </Panel>
          )}
        </div>
      </div>
    </>
  );
}

function NewsResult({
  report,
  claimReviews,
  requestingReview,
  onRequestReview,
}: {
  report: NewsVerificationReport;
  claimReviews: Record<number, NewsReportClaimReview>;
  requestingReview: number | null;
  onRequestReview: (claimIndex: number) => void;
}) {
  const style =
    report.verdict === "Supported by Evidence"
      ? "status-supported"
      : report.verdict === "Contradicted by Evidence"
        ? "status-discrepancy"
        : "status-insufficient";

  return (
    <div className="space-y-4">
      <Panel className="p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="eyebrow mb-2">EVIDENCE ASSESSMENT</p>
            <p className="text-sm font-semibold text-white">Submitted claim analysis</p>
          </div>
          <span className={`rounded-full border px-3 py-1.5 text-xs font-semibold ${style}`}>{report.verdict}</span>
        </div>
        <p className="mt-4 text-xs leading-5 text-slate-300">{report.explanation}</p>
        <p className="mt-2 text-[11px] leading-5 text-slate-400">{report.evidence_policy}</p>
        <p className="mt-2 font-mono text-[10px] text-slate-500">
          Analyzed {new Date(report.analyzed_at).toLocaleString()}
          {report.processing_ms !== undefined && ` · ${(report.processing_ms / 1000).toFixed(2)}s backend processing`}
        </p>
        <a
          href={api.reportPdfUrl("news", report.id)}
          className="mt-4 inline-flex items-center gap-2 text-xs font-medium text-cyan hover:underline"
        >
          <ArrowDownToLine size={14} /> Download cited PDF report
        </a>
      </Panel>

      <Panel className="p-5 sm:p-6">
        <div className="flex flex-wrap gap-4 font-mono text-[11px] text-slate-400">
          <span>NER: {report.entity_model_status.status}</span>
          <span>NLI: {report.nli_model_status.status}</span>
          <span>Semantic retrieval: {report.claims[0]?.retrieval_status.status ?? "not reported"}</span>
        </div>
        {report.named_entities.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {report.named_entities.map((item, index) => (
              <span key={`${item.text}-${index}`} className="rounded-full border border-line px-2.5 py-1 text-[10px] text-slate-400">
                {item.entity}: {item.text} · raw {item.score.toFixed(2)}
              </span>
            ))}
          </div>
        )}
        <p className="mt-2 text-[11px] text-slate-500">Named entities are model suggestions, not evidence or verdict inputs.</p>
      </Panel>

      {report.claims.map((claim, index) => (
        <Panel key={`${index}-${claim.claim}`} className="p-5 sm:p-6">
          <p className="text-sm font-medium leading-6 text-slate-100">{claim.claim}</p>
          <p className="mt-2 text-xs text-slate-400">
            Claim assessment: <span className="font-semibold text-slate-200">{claim.verdict.replaceAll("_", " ")}</span> ·{" "}
            {claim.explanation}
          </p>
          {claim.temporal_context && (
            <p className="mt-2 text-[11px] leading-4 text-slate-500">
              {claim.temporal_context.note}
              {claim.temporal_context.explicit_year_mentions.length > 0 &&
                ` Year references: ${claim.temporal_context.explicit_year_mentions.join(", ")}.`}
            </p>
          )}

          {claim.evidence.length ? (
            <div className="mt-4 space-y-3">
              {claim.evidence.map((item, evidenceIndex) => {
                const citationHash = item.citation?.content_sha256 ?? item.citation?.document_sha256;
                return (
                  <div
                    key={`${item.citation?.chunk_id ?? item.citation?.article_id ?? evidenceIndex}`}
                    className="rounded-xl border border-line bg-white/[0.02] p-3.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[10px] text-slate-400">
                      <span className="uppercase tracking-wider">
                        NLI: {item.assessment.label} · {item.assessment.method}
                      </span>
                      <span>
                        retrieval rank {item.similarity.toFixed(3)} (not proof)
                        {item.assessment.confidence !== null && ` · raw score ${item.assessment.confidence.toFixed(3)}`}
                      </span>
                    </div>
                    {item.citation && (
                      <>
                        <p className="mt-2 text-xs font-semibold text-slate-200">
                          {item.citation.authority} · {item.citation.title}
                          {item.citation.page_number ? ` · page ${item.citation.page_number}` : ""}
                        </p>
                        <p className="mt-1 text-[11px] text-slate-400">
                          {item.citation.source_type?.replaceAll("_", " ") ?? "approved reference"} · published{" "}
                          {item.citation.published_at ? new Date(item.citation.published_at).toLocaleString() : "date unavailable"} ·
                          retrieved/reviewed{" "}
                          {item.citation.retrieved_at ? new Date(item.citation.retrieved_at).toLocaleString() : "date unavailable"}
                          {item.citation.correction_status && ` · corrections: ${item.citation.correction_status.replaceAll("_", " ")}`}
                        </p>
                        {citationHash && (
                          <p className="mt-1 break-all font-mono text-[10px] text-slate-500">SHA-256 · {citationHash}</p>
                        )}
                        <p className="mt-2 font-mono text-[10px] uppercase tracking-wider text-slate-500">Exact cited passage</p>
                        <blockquote className="mt-1 border-l-2 border-cyan/40 pl-3 text-xs leading-5 text-slate-300">
                          {item.citation.snippet}
                        </blockquote>
                        <a
                          href={item.citation.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="mt-2 inline-flex items-center gap-1.5 text-[11px] font-medium text-cyan hover:underline"
                        >
                          View cited source <ExternalLink size={11} />
                        </a>
                      </>
                    )}
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="mt-4 rounded-xl border border-amber-astra/25 bg-amber-astra/[0.06] p-3.5 text-xs leading-5 text-amber-astra">
              No approved evidence was retrieved. Missing evidence is never treated as proof that a claim is false.
            </div>
          )}

          {claimReviews[index] ? (
            <div className="mt-4 flex flex-wrap items-center gap-2 rounded-xl border border-line bg-white/[0.02] px-3.5 py-2.5 text-[11px]">
              <span className={claimReviews[index].review_status === "completed" ? "font-semibold text-mint" : "font-semibold text-amber-astra"}>
                {claimReviews[index].review_status === "completed"
                  ? `Human review completed · ${(claimReviews[index].reviewer_decision ?? "recorded").replaceAll("_", " ")}`
                  : "Pending human review"}
              </span>
              <span className="text-slate-400">
                {claimReviews[index].review_status === "completed" && claimReviews[index].reviewed_at
                  ? `Reviewed ${new Date(claimReviews[index].reviewed_at!).toLocaleString()}`
                  : `Requested ${new Date(claimReviews[index].created_at).toLocaleString()}`}
              </span>
              <span className="text-slate-500">· Separate from original AI verdict</span>
            </div>
          ) : (
            <button
              type="button"
              disabled={requestingReview === index}
              onClick={() => onRequestReview(index)}
              className="mt-4 rounded-xl border border-cyan/30 bg-cyan/10 px-3.5 py-2 text-[11px] font-semibold text-cyan transition hover:bg-cyan/15 disabled:opacity-50"
            >
              {requestingReview === index ? "Requesting…" : "Request human review"}
            </button>
          )}
        </Panel>
      ))}
      <p className="px-1 text-[11px] leading-5 text-slate-500">{report.disclaimer}</p>
    </div>
  );
}

function NewsVerificationProgress({ elapsedSeconds }: { elapsedSeconds: number }) {
  const stage = elapsedSeconds < 1 ? 0 : elapsedSeconds < 3 ? 1 : 2;
  const steps = [
    "Splitting text into sentence-level claims",
    "Retrieving approved evidence & reusing cached embeddings",
    "Running batched NLI assessment & building exact citations",
  ];
  return (
    <Panel className="p-5 sm:p-6">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 text-sm font-semibold text-white">
          <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan/25 border-t-cyan" />
          Verifying claims against approved evidence…
        </div>
        <span className="font-mono text-xs text-slate-400">{elapsedSeconds}s</span>
      </div>
      <ol className="mt-4 space-y-2.5">
        {steps.map((label, index) => (
          <li
            key={label}
            className={`flex items-center gap-2.5 text-xs ${
              index < stage ? "text-mint" : index === stage ? "text-cyan" : "text-slate-500"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                index < stage ? "bg-mint" : index === stage ? "bg-cyan" : "bg-slate-600"
              }`}
            />
            {label}
          </li>
        ))}
      </ol>
      {elapsedSeconds >= 5 && (
        <p className="mt-4 rounded-xl border border-amber-astra/25 bg-amber-astra/[0.06] px-3.5 py-2.5 text-xs leading-5 text-amber-astra">
          First request after backend startup may take longer while local pretrained models load into memory.
        </p>
      )}
    </Panel>
  );
}

export function NewsVerificationPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [text, setText] = useState("");
  const [report, setReport] = useState<NewsVerificationReport | null>(null);
  const [recent, setRecent] = useState<Array<Pick<NewsVerificationReport, "id" | "created_at" | "verdict"> & { preview: string }> | null>(null);
  const [busy, setBusy] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [error, setError] = useState("");
  const [claimReviews, setClaimReviews] = useState<Record<number, NewsReportClaimReview>>({});
  const [requestingReview, setRequestingReview] = useState<number | null>(null);

  async function loadSavedReport(reportId: string, updateUrl = true) {
    setError("");
    try {
      const [loadedReport, reviews] = await Promise.all([
        api.newsReport(reportId),
        api.newsReportReviews(reportId),
      ]);
      setReport(loadedReport);
      setClaimReviews(Object.fromEntries(reviews.map((review) => [review.claim_index, review])));
      if (updateUrl) {
        setSearchParams({ report: reportId }, { replace: true });
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load saved report.");
    }
  }

  useEffect(() => {
    api.newsReports().then(setRecent).catch((reason: Error) => setError(reason.message));
  }, []);
  useEffect(() => {
    const savedId = searchParams.get("report");
    if (savedId && savedId !== report?.id) {
      void loadSavedReport(savedId, false);
    }
  }, [searchParams]);
  useEffect(() => {
    if (!busy) {
      setElapsedSeconds(0);
      return;
    }
    const timer = window.setInterval(() => setElapsedSeconds((seconds) => seconds + 1), 1000);
    return () => window.clearInterval(timer);
  }, [busy]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setReport(null);
    setClaimReviews({});
    try {
      const result = await api.verifyNews(text);
      setReport(result);
      setSearchParams({ report: result.id }, { replace: true });
      const [reportsList, reviews] = await Promise.all([
        api.newsReports(),
        api.newsReportReviews(result.id),
      ]);
      setRecent(reportsList);
      setClaimReviews(Object.fromEntries(reviews.map((review) => [review.claim_index, review])));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not verify the submitted text.");
    } finally {
      setBusy(false);
    }
  }

  async function requestHumanReview(claimIndex: number) {
    if (!report) return;
    setError("");
    setRequestingReview(claimIndex);
    try {
      await api.requestNewsReview(report.id, claimIndex);
      const reviews = await api.newsReportReviews(report.id);
      setClaimReviews(Object.fromEntries(reviews.map((review) => [review.claim_index, review])));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not request human review.");
    } finally {
      setRequestingReview(null);
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="PUBLIC CLAIM REVIEW"
        title="Defence news verification"
        description="Compare a claim or paragraph against approved public evidence with source provenance and publication dates."
        action={
          <Link
            to="/news-review"
            className="inline-flex items-center gap-2 rounded-xl border border-line bg-panel px-4 py-2 text-xs font-medium text-slate-200 transition hover:border-cyan/40 hover:text-cyan"
          >
            <ShieldCheck size={14} /> Source &amp; claim review
          </Link>
        }
      />
      <div className="grid items-start gap-5 xl:grid-cols-[.82fr_1.18fr]">
        <div className="space-y-4">
          <Panel className="p-5 sm:p-6">
            <form onSubmit={submit}>
              <label htmlFor="news-claim" className="text-sm font-semibold text-white">Claim, headline, or paragraph</label>
              <p className="mt-1 text-xs leading-5 text-slate-400">
                Up to 10,000 characters; segmented into up to 10 sentence-level assessments.
              </p>
              <textarea
                id="news-claim"
                required
                minLength={3}
                maxLength={10000}
                value={text}
                onChange={(event) => setText(event.target.value)}
                rows={9}
                placeholder="Paste a public claim for evidence review…"
                className={`${inputFieldClass} mt-4 resize-y leading-6`}
              />
              {error && <div className="mt-4"><ErrorMessage>{error}</ErrorMessage></div>}
              <button
                disabled={text.trim().length < 3 || busy}
                className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg bg-cta px-4 py-2.5 text-xs font-semibold text-[var(--accent-cta-text)] transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-45"
              >
                {busy ? (
                  <>
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                    Retrieving approved evidence…
                  </>
                ) : (
                  <>
                    <Activity size={15} /> Analyze claims
                  </>
                )}
              </button>
            </form>
          </Panel>

          {recent && (
            <Panel className="p-5">
              <p className="text-sm font-semibold text-white">Recent claim checks</p>
              {recent.length ? (
                <div className="mt-3 divide-y divide-line">
                  {recent.slice(0, 5).map((item) => (
                    <button
                      type="button"
                      key={item.id}
                      onClick={() => void loadSavedReport(item.id)}
                      className="block w-full py-3 text-left transition hover:bg-white/[0.02]"
                    >
                      <p className="line-clamp-2 text-xs font-medium text-slate-200">{item.preview}</p>
                      <p className="mt-1 text-[11px] text-slate-500">
                        {item.verdict} · {new Date(item.created_at).toLocaleDateString()}
                      </p>
                    </button>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-xs text-slate-500">No saved claim analyses yet.</p>
              )}
            </Panel>
          )}
        </div>

        <div>
          {report ? (
            <NewsResult
              report={report}
              claimReviews={claimReviews}
              requestingReview={requestingReview}
              onRequestReview={requestHumanReview}
            />
          ) : busy ? (
            <NewsVerificationProgress elapsedSeconds={elapsedSeconds} />
          ) : (
            <Panel>
              <EmptyState
                icon={FileText}
                title="Your evidence assessment appears here"
                detail="Citations identify reviewed sources; model outputs and similarity ranks are labeled explicitly."
              />
            </Panel>
          )}
        </div>
      </div>
    </>
  );
}

function ModelStatusPanel({ summary }: { summary: AnalysisSummary }) {
  const items = [
    ["URL classifier", summary.models.url_classifier.status, summary.models.url_classifier.method],
    ["Natural language inference", summary.models.nli.status, summary.models.nli.model],
    ["Named entities", summary.models.ner.status, summary.models.ner.model],
  ];
  return (
    <Panel className="p-5 sm:p-6">
      <p className="text-sm font-semibold text-white">Model availability</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        {items.map(([name, status, detail]) => (
          <div key={name} className="rounded-xl border border-line bg-white/[0.02] p-3.5">
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-semibold text-slate-200">{name}</p>
              <LocalModelBadge status={status} />
            </div>
            <p className="mt-2 break-words text-[11px] leading-4 text-slate-400">{detail}</p>
          </div>
        ))}
      </div>
      <p className="mt-3 text-[11px] text-slate-500">Model states are read from the running backend; no simulated metrics.</p>
    </Panel>
  );
}

export function AnalyticsPage() {
  const [summary, setSummary] = useState<AnalysisSummary | null>(null);
  const [history, setHistory] = useState<AnalysisHistoryRecord[] | null>(null);
  const [error, setError] = useState("");
  const [kind, setKind] = useState("all");
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");

  useEffect(() => {
    api.analyticsSummary().then(setSummary).catch((reason: Error) => setError(reason.message));
  }, []);
  useEffect(() => {
    setHistory(null);
    api.analysisHistory({ kind, status, search }).then(setHistory).catch((reason: Error) => setError(reason.message));
  }, [kind, status, search]);

  const chartData = summary
    ? [
        { name: "Recruitment", value: summary.recruitment.total, fill: "var(--accent-primary)" },
        { name: "Website risk", value: summary.website_risk.total, fill: "var(--status-success)" },
        { name: "News claims", value: summary.news_verification.total, fill: "var(--accent-cta)" },
      ]
    : [];
  const riskChartData = summary
    ? Object.entries(summary.website_risk.by_category).map(([name, value]) => ({
        name,
        value,
        fill:
          name === "High Risk"
            ? "var(--status-danger)"
            : name === "Elevated Risk"
              ? "var(--status-warning)"
              : name === "Low Observed Risk"
                ? "var(--status-success)"
                : "var(--text-muted)",
      }))
    : [];

  return (
    <>
      <PageHeading
        eyebrow="DATABASE ANALYTICS"
        title="Advanced analytics"
        description="Submission counts, distributions, and history queried directly from the configured application database."
      />
      {error && <div className="mb-5"><ErrorMessage>{error}</ErrorMessage></div>}
      {!summary ? (
        <Panel>
          <Loading label="Loading database aggregates…" />
        </Panel>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard label="Total submissions" value={String(summary.total_submissions)} note="All persisted report types" icon={Activity} tone="cyan" />
            <MetricCard label="Recruitment checks" value={String(summary.recruitment.total)} note="Saved PDF verification reports" icon={FileText} tone="astra" />
            <MetricCard label="Website analyses" value={String(summary.website_risk.total)} note="Offline URL assessments" icon={Globe2} tone="mint" />
            <MetricCard label="News claims" value={String(summary.news_verification.total)} note="Evidence-based claim reports" icon={ShieldAlert} tone="amber" />
          </div>

          <Panel className="mt-5 flex flex-wrap items-center justify-between gap-4 p-5">
            <div>
              <p className="text-sm font-semibold text-white">Approved news-source coverage</p>
              <p className="mt-1 text-xs text-slate-400">
                {summary.news_sources.approved} approved article(s) across {Object.keys(summary.news_sources.by_source_type).length} source class(es);{" "}
                {summary.news_sources.pending_review} awaiting source review.
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                Open claim-review requests: {summary.news_sources.pending_claim_reviews} · Pending discovery candidates:{" "}
                {summary.news_sources.pending_discovery_candidates ?? 0}. All values are database counts.
              </p>
            </div>
            <Link
              to="/news-review"
              className="rounded-xl border border-cyan/30 bg-cyan/10 px-4 py-2 text-xs font-semibold text-cyan transition hover:bg-cyan/15"
            >
              Review news evidence
            </Link>
          </Panel>

          <div className="mt-5 grid gap-5 xl:grid-cols-2">
            <Panel className="p-5 sm:p-6">
              <p className="text-sm font-semibold text-white">Submissions by module</p>
              {summary.total_submissions ? (
                <div className="mt-4 h-[230px]">
                  <Suspense fallback={<Loading label="Loading chart…" />}>
                    <AnalyticsChart data={chartData} />
                  </Suspense>
                </div>
              ) : (
                <EmptyState title="No analytics yet" detail="Persisted submissions will appear after the first completed analysis." />
              )}
            </Panel>

            <div className="space-y-5">
              <Panel className="p-5">
                <p className="text-sm font-semibold text-white">Observed URL risk distribution</p>
                <p className="mt-1 text-[11px] text-slate-400">Rule categories from saved URL assessments; not a site-safety metric.</p>
                {riskChartData.length ? (
                  <div className="mt-3 h-[170px]">
                    <Suspense fallback={<Loading label="Loading chart…" />}>
                      <AnalyticsChart data={riskChartData} />
                    </Suspense>
                  </div>
                ) : (
                  <p className="mt-4 text-xs text-slate-500">No website analyses in the database.</p>
                )}
              </Panel>

              <Panel className="p-5">
                <p className="text-sm font-semibold text-white">Verdict distributions</p>
                <div className="mt-4 grid gap-3 sm:grid-cols-3">
                  {[
                    ["Recruitment", summary.recruitment.by_verdict],
                    ["Website risk", summary.website_risk.by_category],
                    ["News claims", summary.news_verification.by_verdict],
                  ].map(([label, values]) => (
                    <div key={label as string} className="rounded-xl border border-line bg-white/[0.02] p-3">
                      <p className="text-xs font-semibold text-slate-200">{label as string}</p>
                      <ul className="mt-2 space-y-1.5">
                        {Object.entries(values as Record<string, number>).length ? (
                          Object.entries(values as Record<string, number>).map(([key, value]) => (
                            <li key={key} className="flex justify-between gap-2 text-[11px] text-slate-400">
                              <span className="truncate">{key}</span>
                              <span className="font-mono text-slate-200">{value}</span>
                            </li>
                          ))
                        ) : (
                          <li className="text-[11px] text-slate-500">No records</li>
                        )}
                      </ul>
                    </div>
                  ))}
                </div>
              </Panel>

              <Panel className="p-5">
                <p className="text-sm font-semibold text-white">Approved evidence catalog</p>
                <p className="mt-2 text-3xl font-semibold text-white tabular-nums">{summary.approved_evidence_sources.total}</p>
                <p className="mt-1 text-xs text-slate-400">Approved reference versions only</p>
                <div className="mt-3 space-y-1.5">
                  {Object.entries(summary.approved_evidence_sources.by_authority).map(([authority, count]) => (
                    <p key={authority} className="flex justify-between text-[11px] text-slate-400">
                      <span>{authority}</span>
                      <span className="font-mono text-slate-200">{count}</span>
                    </p>
                  ))}
                </div>
              </Panel>
            </div>
          </div>

          <div className="mt-5">
            <ModelStatusPanel summary={summary} />
          </div>

          <Panel className="mt-5 overflow-hidden">
            <div className="flex flex-wrap items-end justify-between gap-4 border-b border-line p-5">
              <div>
                <p className="text-sm font-semibold text-white">Filterable analysis history</p>
                <p className="mt-1 text-xs text-slate-400">Search by saved report fields and filter by module or verdict.</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <select
                  aria-label="Filter by report type"
                  value={kind}
                  onChange={(event) => {
                    setKind(event.target.value);
                    setStatus("");
                  }}
                  className="rounded-xl border border-line bg-[var(--bg-inset)] px-3 py-2 text-xs text-slate-200"
                >
                  <option value="all">All modules</option>
                  <option value="recruitment">Recruitment</option>
                  <option value="website">Website risk</option>
                  <option value="news">News claims</option>
                </select>
                <select
                  aria-label="Filter by result"
                  value={status}
                  onChange={(event) => setStatus(event.target.value)}
                  className="rounded-xl border border-line bg-[var(--bg-inset)] px-3 py-2 text-xs text-slate-200"
                >
                  <option value="">All results</option>
                  {[
                    ...new Set([
                      ...Object.keys(summary.recruitment.by_verdict),
                      ...Object.keys(summary.website_risk.by_category),
                      ...Object.keys(summary.news_verification.by_verdict),
                    ]),
                  ].map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
                <label className="flex items-center gap-2 rounded-xl border border-line bg-[var(--bg-inset)] px-3">
                  <Search size={13} className="text-slate-500" />
                  <input
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Search reports"
                    className="w-36 border-0 bg-transparent py-2 text-xs text-slate-200 outline-none focus:ring-0 placeholder:text-slate-500"
                  />
                </label>
              </div>
            </div>
            {history === null ? (
              <Loading />
            ) : history.length ? (
              <div className="divide-y divide-line">
                {history.map((item) => (
                  <div key={`${item.kind}-${item.id}`} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-medium text-slate-200">{item.title}</p>
                      <p className="mt-1 text-[11px] text-slate-500">
                        {item.kind} · {item.detail} · {new Date(item.created_at).toLocaleString()}
                      </p>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="max-w-52 text-right text-[11px] text-slate-400">{item.status}</span>
                      <a
                        href={api.reportPdfUrl(item.kind, item.id)}
                        aria-label={`Download ${item.kind} PDF report`}
                        className="text-cyan hover:opacity-80"
                      >
                        <ArrowDownToLine size={15} />
                      </a>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState title="No matching reports" detail="Try changing the filters or complete a new analysis." />
            )}
          </Panel>
        </>
      )}
    </>
  );
}

export function UnifiedReportsPage() {
  const [history, setHistory] = useState<AnalysisHistoryRecord[] | null>(null);
  const [error, setError] = useState("");
  const [kind, setKind] = useState("all");
  const [search, setSearch] = useState("");

  useEffect(() => {
    setHistory(null);
    api.analysisHistory({ kind, search }).then(setHistory).catch((reason: Error) => setError(reason.message));
  }, [kind, search]);

  return (
    <>
      <PageHeading
        eyebrow="SAVED REPORTS"
        title="Reports history"
        description="Search and filter persisted recruitment, URL-risk, and news analyses; export individual evidence reports as PDFs."
      />
      {error && <div className="mb-5"><ErrorMessage>{error}</ErrorMessage></div>}
      <Panel className="overflow-hidden">
        <div className="flex flex-wrap gap-2 border-b border-line p-4">
          <select
            aria-label="Filter report type"
            value={kind}
            onChange={(event) => setKind(event.target.value)}
            className="rounded-xl border border-line bg-[var(--bg-inset)] px-3 py-2 text-xs text-slate-200"
          >
            <option value="all">All modules</option>
            <option value="recruitment">Recruitment</option>
            <option value="website">Website risk</option>
            <option value="news">News claims</option>
          </select>
          <label className="flex items-center gap-2 rounded-xl border border-line bg-[var(--bg-inset)] px-3">
            <Search size={13} className="text-slate-500" />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search reports"
              className="w-48 border-0 bg-transparent py-2 text-xs text-slate-200 outline-none focus:ring-0 placeholder:text-slate-500"
            />
          </label>
        </div>
        {history === null ? (
          <Loading />
        ) : history.length ? (
          <div className="divide-y divide-line">
            {history.map((item) => (
              <div key={`${item.kind}-${item.id}`} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-medium text-slate-200">{item.title}</p>
                  <p className="mt-1 text-[11px] text-slate-500">
                    {item.kind} · {item.detail} · {new Date(item.created_at).toLocaleString()}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="max-w-52 text-right text-[11px] text-slate-400">{item.status}</span>
                  <a
                    href={api.reportPdfUrl(item.kind, item.id)}
                    className="inline-flex items-center gap-1.5 text-xs font-medium text-cyan hover:underline"
                  >
                    <ArrowDownToLine size={14} /> PDF
                  </a>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No saved reports"
            detail="Completed analyses will be listed here with their downloadable PDF evidence reports."
          />
        )}
      </Panel>
    </>
  );
}
