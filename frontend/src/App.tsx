import { useEffect, useMemo, useState } from "react";
import { lazy, Suspense } from "react";
import type { FormEvent } from "react";
import { Link, Route, Routes, useNavigate, useParams } from "react-router-dom";
import { Activity, ArrowRight, Check, Clock3, FileCheck2, FileText, Fingerprint, Globe2, Radar, ShieldAlert, ShieldCheck, UploadCloud } from "lucide-react";
import { api } from "./api";
import { AnalyticsPage, NewsVerificationPage, UnifiedReportsPage, WebsiteRiskPage } from "./AnalysisPages";
import {
  AppShell, ButtonLink, DownloadLink, EmptyState, ErrorMessage, EvidenceCard, FileName, Loading, MetricCard, PageHeading,
  Panel, StatusBadge, StatusLegend,
} from "./components";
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

function Landing() {
  return <div className="min-h-screen overflow-hidden bg-ink text-slate-100">
    <header className="relative z-10 mx-auto flex max-w-7xl items-center justify-between px-6 py-6 lg:px-10">
      <Link to="/" className="flex items-center gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl border border-cyan/20 bg-cyan/[0.08] text-cyan"><ShieldCheck size={20} /></span><span className="text-sm font-bold tracking-[0.14em]">VAJRA-NET <span className="text-cyan">AI</span></span></Link>
      <div className="flex items-center gap-3"><Link to="/about" className="hidden text-xs text-slate-400 hover:text-white sm:inline">About platform</Link><ButtonLink to="/dashboard">Open workspace <ArrowRight size={14} /></ButtonLink></div>
    </header>
    <section className="relative mx-auto grid max-w-7xl items-center gap-12 px-6 pb-20 pt-16 lg:grid-cols-[1.05fr_.95fr] lg:px-10 lg:pb-28 lg:pt-24">
      <div className="absolute -left-40 top-8 h-96 w-96 rounded-full bg-cyan/[0.055] blur-[110px]" />
      <div className="relative">
        <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-cyan/15 bg-cyan/[0.045] px-3 py-2 text-[10px] font-semibold tracking-[0.16em] text-cyan"><span className="h-1.5 w-1.5 rounded-full bg-mint" />PUBLIC INFORMATION · EVIDENCE-LED</div>
        <h1 className="max-w-3xl text-4xl font-semibold leading-[1.13] tracking-tight text-white sm:text-5xl lg:text-[58px]">Trust starts with<br /><span className="text-cyan">what can be verified.</span></h1>
        <p className="mt-6 max-w-xl text-sm leading-7 text-slate-400 sm:text-base">Analyze recruitment notices against cited reference documents. See what matches, what differs, and where evidence is still missing.</p>
        <div className="mt-8 flex flex-wrap gap-3"><ButtonLink to="/recruitment">Verify a document <ArrowRight size={15} /></ButtonLink><ButtonLink to="/dashboard" secondary>View dashboard</ButtonLink></div>
        <p className="mt-6 text-[11px] text-slate-600">No reference, no claim. The catalog starts empty until an administrator adds reviewed public sources.</p>
      </div>
      <div className="relative">
        <div className="rounded-2xl border border-white/[0.09] bg-[#0b1926]/90 p-5 shadow-[0_30px_90px_rgba(0,0,0,.32)] sm:p-7">
          <div className="flex items-center justify-between border-b border-white/[0.07] pb-5"><div><p className="eyebrow">VERIFICATION PROTOCOL</p><p className="mt-1 text-sm font-medium text-white">Evidence trace</p></div><span className="grid h-9 w-9 place-items-center rounded-xl border border-cyan/15 bg-cyan/[0.06] text-cyan"><Fingerprint size={18} /></span></div>
          <div className="space-y-5 py-6">
            {[["01", "Extract", "Read document text & recruitment details"], ["02", "Compare", "Match fields to curated public sources"], ["03", "Explain", "Show citations, gaps & discrepancies"]].map(([number, title, detail], i) => <div key={number} className="flex gap-4"><div className={`grid h-8 w-8 shrink-0 place-items-center rounded-lg border text-[10px] font-semibold ${i === 0 ? "border-cyan/20 bg-cyan/[0.08] text-cyan" : "border-white/[0.07] bg-white/[0.025] text-slate-500"}`}>{number}</div><div><p className="text-sm font-medium text-slate-200">{title}</p><p className="mt-1 text-xs text-slate-500">{detail}</p></div><span className="ml-auto mt-2 h-1.5 w-1.5 rounded-full bg-cyan/70" /></div>)}
          </div>
          <div className="rounded-xl border border-amber-300/15 bg-amber-200/[0.035] p-4"><div className="flex items-center gap-2 text-xs font-medium text-amber-100"><ShieldAlert size={14} />Uncertainty is a valid result</div><p className="mt-1.5 text-xs leading-5 text-slate-500">If evidence is absent or incomplete, the platform says so. It never invents a verification outcome.</p></div>
        </div>
        <div className="absolute -bottom-4 -left-5 -z-10 h-40 w-40 rounded-full bg-cyan/[0.06] blur-3xl" />
      </div>
    </section>
    <section className="border-y border-white/[0.06] bg-white/[0.012]">
      <div className="mx-auto grid max-w-7xl gap-7 px-6 py-8 sm:grid-cols-3 lg:px-10">
        {[["Source-backed", "Each comparison can point to its catalog citation."], ["Privacy conscious", "PDF text is analyzed locally by your backend."], ["Built for uncertainty", "Missing coverage is shown, never filled with guesses."]].map(([title, detail]) => <div key={title} className="flex gap-3"><span className="mt-0.5 text-mint"><Check size={16} /></span><div><p className="text-xs font-medium text-slate-200">{title}</p><p className="mt-1 text-xs leading-5 text-slate-500">{detail}</p></div></div>)}
      </div>
    </section>
    <footer className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-6 py-6 text-[10px] text-slate-600 lg:px-10"><span>VAJRA-NET AI · A B.Tech CSE research foundation</span><span>Verify Intelligence. Detect Deception. Build Trust.</span></footer>
  </div>;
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
      { name: "Supported", reports: (analytics.recruitment.by_verdict[verdicts[0]] ?? 0) + (analytics.news_verification.by_verdict["Supported by Evidence"] ?? 0), fill: "#8ce0b5" },
      { name: "Discrepancy", reports: analytics.recruitment.by_verdict[verdicts[1]] ?? 0, fill: "#fb8d91" },
      { name: "Contradicted", reports: analytics.news_verification.by_verdict["Contradicted by Evidence"] ?? 0, fill: "#fb8d91" },
      { name: "Human review", reports: analytics.news_verification.by_verdict["Human Review Required"] ?? 0, fill: "#f4cd76" },
      { name: "High URL risk", reports: analytics.website_risk.by_category["High Risk"] ?? 0, fill: "#fb8d91" },
      { name: "Elevated URL risk", reports: analytics.website_risk.by_category["Elevated Risk"] ?? 0, fill: "#f4cd76" },
      { name: "Low URL risk", reports: analytics.website_risk.by_category["Low Observed Risk"] ?? 0, fill: "#8ce0b5" },
      { name: "Insufficient", reports: (analytics.recruitment.by_verdict[verdicts[2]] ?? 0) + (analytics.news_verification.by_verdict["Insufficient Evidence"] ?? 0) + (analytics.website_risk.by_category["Insufficient Information"] ?? 0), fill: "#f4cd76" },
    ];
  }, [analytics]);

  return <><PageHeading eyebrow="INTELLIGENCE OVERVIEW" title="Verification dashboard" description="A clear view of your document checks, report history and evidence coverage." action={<ButtonLink to="/recruitment"><UploadCloud size={15} /> Analyze document</ButtonLink>} />
    {error && <ErrorMessage>{error}</ErrorMessage>}
    <div className="mb-6 flex items-center gap-2 text-xs text-slate-500"><span className={`h-1.5 w-1.5 rounded-full ${apiOnline ? "bg-mint" : apiOnline === false ? "bg-rose-300" : "bg-amber-200"}`} />API {apiOnline ? "connected" : apiOnline === false ? "offline" : "checking"} <span className="text-slate-700">·</span> Real reports only</div>
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <MetricCard label="Total submissions" value={analytics ? String(analytics.total_submissions) : "—"} note="All saved analysis modules" icon={FileText} />
      <MetricCard label="Website risk checks" value={analytics ? String(analytics.website_risk.total) : "—"} note="Offline URL assessments" icon={Globe2} tone="mint" />
      <MetricCard label="News claim checks" value={analytics ? String(analytics.news_verification.total) : "—"} note="Approved-source comparisons" icon={Activity} />
      <MetricCard label="Approved references" value={approvedReferences ? String(approvedReferences.length) : "—"} note="Only reviewed versions are searchable" icon={FileCheck2} tone="mint" />
    </div>
    {analytics && <Panel className="mt-5 flex flex-wrap items-center justify-between gap-4 p-5">
      <div><p className="text-xs font-medium text-slate-200">News evidence coverage</p><p className="mt-1 text-[10px] text-slate-500">{analytics.news_sources.approved} approved article records · {Object.entries(analytics.news_sources.by_source_type).map(([type, count]) => `${type.replaceAll("_", " ")} ${count}`).join(" · ") || "no approved article sources"}</p><p className="mt-1 text-[10px] text-slate-600">{analytics.news_sources.pending_review} article(s) and {analytics.news_sources.pending_claim_reviews} claim(s) awaiting human review.</p></div>
      <Link to="/news-review" className="inline-flex items-center gap-2 rounded-lg border border-cyan/20 px-3 py-2 text-xs text-cyan hover:bg-cyan/[0.05]"><ShieldCheck size={14} />Open review queue</Link>
    </Panel>}
    <Panel className="mt-5 p-5 sm:p-6">
      <div className="mb-4"><p className="text-sm font-medium text-white">Model inference status</p><p className="mt-1 text-xs text-slate-500">Unavailable pretrained models are never represented as completed AI inference.</p></div>
      {models ? <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          ["Embeddings", models.embedding.status, models.embedding.implementation],
          ["NLI", models.nli.status, models.nli.model],
          ["Named entities", models.ner.status, models.ner.model],
          ["Explanations", models.explanation.status, models.explanation.method],
        ].map(([label, status, detail]) => <div key={label} className="rounded-lg border border-white/[0.06] bg-white/[0.015] p-3"><div className="flex items-center justify-between gap-2"><p className="text-xs font-medium text-slate-200">{label}</p><span className={`rounded-full px-2 py-1 text-[9px] ${status === "loaded" || status === "ready" ? "bg-mint/10 text-mint" : status === "unavailable" ? "bg-rose-300/10 text-rose-200" : "bg-amber-100/[0.06] text-amber-200"}`}>{modelStatusLabel(status)}</span></div><p className="mt-2 break-words text-[10px] leading-4 text-slate-500">{detail}</p></div>)}
      </div> : <Loading label="Checking local model state…" />}
      <p className="mt-3 text-[10px] text-slate-600">Without cached model weights, retrieval uses explicitly labeled lexical vectors, NLI remains insufficient, and explanations stay deterministic.</p>
    </Panel>
    <div className="mt-5 grid gap-5 xl:grid-cols-[1.1fr_.9fr]">
      <Panel className="p-5 sm:p-6"><div className="flex items-start justify-between"><div><p className="text-sm font-medium text-white">Verification outcomes</p><p className="mt-1 text-xs text-slate-500">Counts from saved analysis reports</p></div><Activity size={17} className="text-cyan" /></div>
        {analytics ? analytics.total_submissions ? <div className="mt-6 h-[205px]"><Suspense fallback={<Loading label="Loading analytics…" />}><DashboardChart data={chartData} /></Suspense></div> : <EmptyState icon={Radar} title="No verification data yet" detail="Complete an analysis to populate this chart with actual database records." action={<ButtonLink to="/recruitment">Start an analysis <ArrowRight size={13} /></ButtonLink>} /> : <Loading />}</Panel>
      <Panel className="p-5 sm:p-6"><div className="flex items-start justify-between"><div><p className="text-sm font-medium text-white">Recent analyses</p><p className="mt-1 text-xs text-slate-500">Persisted locally in your configured database</p></div><Clock3 size={17} className="text-slate-500" /></div>
        {!history ? <Loading /> : history.length ? <div className="mt-4 divide-y divide-white/[0.06]">{history.slice(0, 5).map((item) => <div key={`${item.kind}-${item.id}`} className="flex items-center justify-between gap-3 py-3"><Link to={item.kind === "recruitment" ? `/reports/${item.id}` : "/reports"} className="min-w-0"><p className="truncate text-xs font-medium text-slate-200">{item.title}</p><p className="mt-1 truncate text-[10px] text-slate-500">{item.kind} · {item.detail} · {new Date(item.created_at).toLocaleDateString()}</p></Link><span className="text-right text-[10px] text-slate-400">{item.status}</span></div>)}</div> : <EmptyState title="History is empty" detail="Completed reports will appear here." />}</Panel>
    </div>
    <Panel className="mt-5 flex flex-wrap items-center justify-between gap-4 p-5"><div><p className="text-xs font-medium text-slate-200">Evidence coverage matters</p><p className="mt-1 text-xs text-slate-500">No source records means every claim remains unverified. This workspace has no bundled official notices.</p></div><Link to="/about" className="inline-flex items-center gap-1.5 text-xs text-cyan hover:text-white">How verification works <ArrowRight size={13} /></Link></Panel>
  </>;
}

function Recruitment() {
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<VerificationReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setError(""); setReport(null); setBusy(true);
    try { setReport(await api.verifyRecruitment(file)); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Could not analyze the document."); }
    finally { setBusy(false); }
  }

  return <><PageHeading eyebrow="DOCUMENT ANALYSIS" title="Recruitment verification" description="Extract notice details and compare them only with human-approved public reference versions." />
    <div className="grid items-start gap-5 xl:grid-cols-[.8fr_1.2fr]">
      <Panel className="p-5 sm:p-6"><form onSubmit={submit}>
        <div className="mb-5"><p className="text-sm font-medium text-white">Upload notification PDF</p><p className="mt-1 text-xs leading-5 text-slate-500">PDF only · Up to 10 MB · Maximum 100 pages</p></div>
        <label htmlFor="document" className={`flex min-h-[205px] cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-5 text-center transition ${file ? "border-cyan/30 bg-cyan/[0.035]" : "border-white/[0.12] bg-white/[0.015] hover:border-cyan/30 hover:bg-cyan/[0.025]"}`}>
          <span className="grid h-11 w-11 place-items-center rounded-xl border border-cyan/15 bg-cyan/[0.06] text-cyan"><UploadCloud size={20} /></span>
          <span className="mt-4 text-sm font-medium text-slate-200">{file ? "Document selected" : "Choose a PDF to analyze"}</span>
          <span className="mt-1.5 max-w-full truncate text-xs text-slate-500">{file ? file.name : "Browse files from your device"}</span>
          <input id="document" type="file" accept="application/pdf,.pdf" className="sr-only" onChange={(event) => { setFile(event.target.files?.[0] ?? null); setReport(null); setError(""); }} />
        </label>
        {file && <div className="mt-3 flex items-center justify-between rounded-lg border border-white/[0.07] px-3 py-2 text-xs text-slate-400"><FileName>{file.name}</FileName><span>{(file.size / 1024 / 1024).toFixed(2)} MB</span></div>}
        {error && <div className="mt-4"><ErrorMessage>{error}</ErrorMessage></div>}
        <button disabled={!file || busy} className="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-cyan px-4 py-3 text-xs font-semibold text-[#06131c] transition hover:bg-[#7ce8f4] disabled:cursor-not-allowed disabled:opacity-45">{busy ? <><span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-900/20 border-t-slate-900" />Analyzing document…</> : <><FileCheck2 size={15} />Extract & compare evidence</>}</button>
        <p className="mt-4 text-[10px] leading-5 text-slate-600">Only PDFs are accepted. Embedded links are not fetched. Pending or unreviewed sources are never used as verification evidence.</p>
      </form></Panel>
      <div>
        {report ? <ReportResult report={report} /> : busy ? <Panel><Loading label="Extracting PDF text and checking available references…" /></Panel> : <Panel><EmptyState icon={Fingerprint} title="Your evidence report appears here" detail="The result will list extracted details, citations, mismatches and evidence gaps after the upload is analyzed." /></Panel>}
      </div>
    </div>
  </>;
}

function ReportResult({ report }: { report: VerificationReport }) {
  const details = [
    ["Organization", report.extracted.organization],
    ["Recruitment title", report.extracted.recruitment_title],
    ["Notification number", report.extracted.notification_number],
  ] as const;
  return <div className="space-y-4">
    <Panel className="p-5 sm:p-6"><div className="flex flex-wrap items-start justify-between gap-3"><div><p className="eyebrow mb-2">VERIFICATION RESULT</p><p className="text-sm font-medium text-white">{report.filename}</p></div><div className="flex flex-wrap items-center gap-3"><DownloadLink href={`data:application/json;charset=utf-8,${encodeURIComponent(JSON.stringify(report, null, 2))}`} filename={`vajra-report-${report.id}.json`}>Download report</DownloadLink><StatusBadge verdict={report.verdict} /></div></div>
      <p className="mt-3 text-xs leading-5 text-slate-300">{report.explanation}</p>
      <p className="mt-2 text-xs leading-5 text-slate-500">{report.disclaimer}</p>
      <div className="mt-4 grid gap-2 sm:grid-cols-3">{details.map(([label, value]) => <div key={label} className="rounded-lg bg-white/[0.025] p-3"><p className="text-[10px] uppercase tracking-wider text-slate-600">{label}</p><p className="mt-1 break-words text-xs text-slate-300">{value || "Not extracted"}</p></div>)}</div>
      <div className="mt-4 flex flex-wrap gap-3 text-[10px] text-slate-500"><span>{report.metadata.pages_analyzed} page(s)</span><span>·</span><span>{report.metadata.ocr_used ? "OCR used" : "Text layer extracted"}</span><span>·</span><span>{report.metadata.matched_reference_count} approved reference match(es)</span><span>·</span><span>Retrieval: {report.metadata.retrieval_method ?? "legacy report"}</span><span>·</span><span>NLI: {report.metadata.nli_model_status ?? "not reported"}</span></div>
    </Panel>
    {report.extraction_confidence && <Panel className="p-5 sm:p-6"><p className="text-sm font-medium text-white">Extraction coverage</p><p className="mt-1 text-xs text-slate-500">Rule and NER scores are not calibrated probabilities; the platform does not invent confidence percentages.</p>
      <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{Object.entries(report.extraction_confidence).map(([field, detail]) => <div key={field} className="flex items-center justify-between gap-3 rounded-lg bg-white/[0.02] px-3 py-2"><span className="text-xs text-slate-300">{field.replaceAll("_", " ")}</span><span className={`text-[10px] ${detail.status === "extracted" ? "text-mint" : "text-amber-200"}`}>{detail.status === "extracted" ? "Detected · uncalibrated" : "Missing"}</span></div>)}</div>
      {!!report.named_entities?.length && <div className="mt-4 border-t border-white/[0.06] pt-3"><p className="text-[10px] uppercase tracking-wider text-slate-500">NER suggestions · not used for verdict</p><div className="mt-2 flex flex-wrap gap-2">{report.named_entities.map((entity, index) => <span key={`${entity.text}-${index}`} className="rounded-full border border-white/[0.08] px-2.5 py-1 text-[10px] text-slate-400">{entity.entity}: {entity.text} · raw {entity.score.toFixed(2)}</span>)}</div></div>}
    </Panel>}
    <Panel className="p-5 sm:p-6"><div className="mb-4 flex flex-wrap items-center justify-between gap-2"><p className="text-sm font-medium text-white">Field-by-field evidence</p><StatusLegend /></div>
      {report.evidence.length ? <div className="space-y-3">{report.evidence.map((item, index) => <EvidenceCard key={`${item.field}-${index}`} item={item} />)}</div> : <div className="rounded-xl border border-amber-200/15 bg-amber-100/[0.025] p-4"><p className="text-xs font-medium text-amber-100">Insufficient Evidence</p><p className="mt-1 text-xs leading-5 text-slate-400">No matching record was found in the local reference catalog. This is not a confirmation or a rejection of the notice.</p></div>}
      {report.references_consulted.length > 0 && <p className="mt-4 text-[10px] text-slate-500">Catalog records consulted: {report.references_consulted.map((item) => item.title).join(", ")}</p>}
    </Panel>
    <p className="px-1 text-[10px] leading-5 text-slate-600">Extraction uses text labels and does not guarantee every requirement or date will be detected. Independently confirm important details with the issuing authority.</p>
  </div>;
}

function ReportDetail() {
  const { id = "" } = useParams();
  const [report, setReport] = useState<VerificationReport | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api.report(id).then(setReport).catch((reason: Error) => setError(reason.message)); }, [id]);
  return <>{error && <ErrorMessage>{error}</ErrorMessage>}{report ? <><PageHeading eyebrow="SAVED REPORT" title={report.extracted.recruitment_title || report.filename} description={`${report.filename} · ${new Date(report.created_at).toLocaleString()}`} action={<StatusBadge verdict={report.verdict} />} /><ReportResult report={report} /></> : !error && <Loading label="Loading saved report…" />}</>;
}

function About() {
  const cards = [
    { icon: FileCheck2, title: "Reference governance", text: "Reference uploads begin pending. Only human-approved, versioned public documents are searchable and eligible as verification evidence." },
    { icon: ShieldCheck, title: "Evidence policy", text: "Exact field conflicts are explicit; NLI cannot override direct field comparisons. Semantic similarity ranks passages but never proves authenticity." },
    { icon: Globe2, title: "Privacy & safety", text: "Recruitment uploads are processed in memory and not retained as files. Reference URLs are checked for HTTPS/private hosts but never fetched." },
  ];
  return <><PageHeading eyebrow="PLATFORM NOTES" title="About VAJRA-NET AI" description="A research foundation for trustworthy, evidence-based verification of publicly available recruitment information." />
    <div className="grid gap-4 lg:grid-cols-3">{cards.map(({ icon: Icon, title, text }) => <Panel key={title} className="p-5"><span className="grid h-9 w-9 place-items-center rounded-lg border border-cyan/15 bg-cyan/[0.06] text-cyan"><Icon size={17} /></span><h2 className="mt-4 text-sm font-medium text-white">{title}</h2><p className="mt-2 text-xs leading-6 text-slate-400">{text}</p></Panel>)}</div>
    <Panel className="mt-5 p-5 sm:p-6"><p className="text-sm font-medium text-white">Model and deployment status</p><ul className="mt-4 space-y-3 text-xs leading-5 text-slate-400">{["Sentence Transformers, NER, and pretrained NLI weights are optional and load only from the local model cache. Their absence is shown as unavailable; no model accuracy is claimed.", "Without embedding weights, a hashed lexical vector fallback ranks passages but is not contextual semantic retrieval. Without NLI weights, unresolved claims stay insufficient.", "Extraction uses conservative labels and may miss scanned pages, tables, unusual layouts, or unlabeled details. OCR requires a local Tesseract executable.", "Source URL checks block obvious local/private destinations but do not validate official-domain ownership. Curator review and source verification remain human responsibilities.", "This project is independent and is not affiliated with or endorsed by the Indian Armed Forces or any defence authority."].map((item) => <li key={item} className="flex gap-2"><span className="text-mint">—</span>{item}</li>)}</ul></Panel>
    <Panel className="mt-5 p-5"><p className="text-xs font-medium text-slate-200">Need a step-by-step method?</p><p className="mt-1 text-xs text-slate-500">See the repository README and documentation for setup, API contract, data model, methodology and evaluation plan.</p></Panel>
  </>;
}

function NotFound() {
  return <Panel><EmptyState icon={Globe2} title="Page not found" detail="This workspace route does not exist." action={<ButtonLink to="/dashboard">Return to dashboard</ButtonLink>} /></Panel>;
}

export default function App() {
  const navigate = useNavigate();
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") navigate("/dashboard"); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navigate]);

  return <Routes>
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
  </Routes>;
}
