import { useState } from "react";
import type { FormEvent } from "react";
import { CheckCircle2, Clock3, ExternalLink, FileText, RefreshCw, ShieldCheck } from "lucide-react";
import { api } from "./api";
import { ButtonLink, EmptyState, ErrorMessage, PageHeading, Panel } from "./components";
import type { NewsArticle, NewsDiscoveryCandidate, NewsFeed, NewsReviewQueueItem } from "./types";

const fieldClass = "mt-1.5 w-full rounded-lg border border-white/10 bg-[#07131e] px-3 py-2.5 text-xs text-slate-200 placeholder:text-slate-600 focus:border-cyan/40 focus:outline-none";
const curatorKeyHelp = "The key stays in this page's memory and is sent only to curator-protected API routes.";
const classifications: NewsArticle["source_type"][] = [
  "official_statement", "independent_reporting", "opinion", "unverified_claim",
];
const corrections: NewsArticle["correction_status"][] = [
  "unknown", "none_known", "corrected", "retracted",
];
type ClaimDecision = "supported" | "contradicted" | "insufficient" | "needs_more_evidence" | "";

export default function NewsReview() {
  const [key, setKey] = useState("");
  const [articles, setArticles] = useState<NewsArticle[] | null>(null);
  const [discoveries, setDiscoveries] = useState<NewsDiscoveryCandidate[] | null>(null);
  const [approvedArticles, setApprovedArticles] = useState<NewsArticle[] | null>(null);
  const [claims, setClaims] = useState<NewsReviewQueueItem[] | null>(null);
  const [completedClaims, setCompletedClaims] = useState<NewsReviewQueueItem[] | null>(null);
  const [feeds, setFeeds] = useState<NewsFeed[] | null>(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [busyId, setBusyId] = useState("");
  const [discoveryExcerpts, setDiscoveryExcerpts] = useState<Record<string, string>>({});
  const [discoveryDates, setDiscoveryDates] = useState<Record<string, string>>({});
  const [discoveryTypes, setDiscoveryTypes] = useState<Record<string, NewsArticle["source_type"]>>({});
  const [discoveryNotes, setDiscoveryNotes] = useState<Record<string, string>>({});
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({});
  const [sourceTypes, setSourceTypes] = useState<Record<string, NewsArticle["source_type"]>>({});
  const [correctionStatuses, setCorrectionStatuses] = useState<Record<string, NewsArticle["correction_status"]>>({});
  const [attestations, setAttestations] = useState<Record<string, boolean>>({});
  const [manual, setManual] = useState({
    source_name: "", source_url: "", publication_timestamp: "", title: "",
    source_type: "official_statement" as NewsArticle["source_type"], content: "",
  });
  const [claimDecisions, setClaimDecisions] = useState<Record<string, ClaimDecision>>({});
  const [claimNotes, setClaimNotes] = useState<Record<string, string>>({});
  const [audit, setAudit] = useState<Array<{ action: string; created_at: string; details: Record<string, unknown> }> | null>(null);
  const [articleAudit, setArticleAudit] = useState<Array<{ articleId: string; action: string; created_at: string; details: Record<string, unknown> }> | null>(null);

  async function loadQueue(preserveNotice = false) {
    setError("");
    if (!preserveNotice) setNotice("");
    setBusy(true);
    try {
      const [pendingDiscoveries, pendingArticles, pendingClaims, finishedClaims, currentApprovedArticles] = await Promise.all([
        api.newsDiscoveryQueue(key),
        api.newsArticleQueue(key),
        api.newsClaimReviewQueue(key),
        api.completedNewsClaimReviews(key),
        api.approvedNewsArticles(),
      ]);
      setDiscoveries(pendingDiscoveries);
      setArticles(pendingArticles);
      setClaims(pendingClaims);
      setCompletedClaims(finishedClaims);
      setApprovedArticles(currentApprovedArticles);
      try {
        setFeeds(await api.newsFeeds(key));
      } catch (reason) {
        setFeeds(null);
        setError(reason instanceof Error ? `Review queues loaded, but feed configuration could not be read: ${reason.message}` : "Review queues loaded, but feed configuration could not be read.");
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load news review data.");
    } finally { setBusy(false); }
  }

  async function addManualArticle(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setError(""); setNotice("");
    try {
      const created = await api.ingestNewsArticle(key, {
        ...manual,
        publication_timestamp: manual.publication_timestamp
          ? new Date(manual.publication_timestamp).toISOString()
          : null,
      });
      setNotice(`Added "${created.title}" to the pending review queue. It is not verification evidence yet.`);
      setManual({ source_name: "", source_url: "", publication_timestamp: "", title: "", source_type: "official_statement", content: "" });
      await loadQueue(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Manual article ingestion failed.");
    } finally { setBusy(false); }
  }

  async function ingestFeed(feed: NewsFeed) {
    setBusyId(feed.id); setError(""); setNotice("");
    try {
      const result = await api.ingestNewsFeed(key, feed.id);
      const discoveryPart = (result.discovery_inserted ?? 0) > 0 || (result.discovery_duplicates ?? 0) > 0
        ? ` Discovery queue: ${result.discovery_inserted ?? 0} new, ${result.discovery_duplicates ?? 0} duplicate(s).`
        : "";
      const warningSuffix = result.warning ? ` Note: ${result.warning}` : "";
      setNotice(`${feed.name}: retrieved ${result.retrieved_items}; added ${result.inserted} pending article(s); ${result.duplicates} duplicate(s).${discoveryPart}${warningSuffix}`);
      await loadQueue(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : `Could not retrieve ${feed.name}.`);
    } finally { setBusyId(""); }
  }

  async function enrichDiscovery(candidate: NewsDiscoveryCandidate) {
    const excerpt = (discoveryExcerpts[candidate.id] ?? "").trim();
    if (excerpt.length < 3) return;
    setBusyId(candidate.id); setError(""); setNotice("");
    try {
      const dateValue = discoveryDates[candidate.id];
      const result = await api.enrichNewsDiscovery(key, candidate.id, {
        content: excerpt,
        source_type: discoveryTypes[candidate.id] ?? candidate.source_type,
        publication_timestamp: dateValue ? new Date(dateValue).toISOString() : null,
        review_notes: (discoveryNotes[candidate.id] ?? "").trim() || undefined,
      });
      setDiscoveryExcerpts((prev) => ({ ...prev, [candidate.id]: "" }));
      setDiscoveryDates((prev) => ({ ...prev, [candidate.id]: "" }));
      setDiscoveryNotes((prev) => ({ ...prev, [candidate.id]: "" }));
      setNotice(`Enriched "${result.article.title}" into Pending source review. It still requires human approval before entering claim verification.`);
      await loadQueue(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not enrich discovery candidate.");
    } finally { setBusyId(""); }
  }

  async function dismissDiscovery(candidate: NewsDiscoveryCandidate) {
    const notes = (discoveryNotes[candidate.id] ?? "").trim();
    if (notes.length < 5) return;
    setBusyId(candidate.id); setError(""); setNotice("");
    try {
      await api.dismissNewsDiscovery(key, candidate.id, notes);
      setDiscoveryNotes((prev) => ({ ...prev, [candidate.id]: "" }));
      setNotice(`Dismissed discovery candidate "${candidate.title}".`);
      await loadQueue(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not dismiss discovery candidate.");
    } finally { setBusyId(""); }
  }

  async function decideArticle(article: NewsArticle, decision: "approve" | "reject") {
    const notes = (reviewNotes[article.id] ?? "").trim();
    if (notes.length < 10) return;
    const sourceReviewed = Boolean(attestations[article.id]);
    setBusyId(article.id); setError(""); setNotice("");
    try {
      await api.decideNewsArticle(key, article.id, {
        decision,
        source_type: sourceTypes[article.id] ?? article.source_type,
        correction_status: correctionStatuses[article.id] ?? article.correction_status,
        source_reviewed: sourceReviewed,
        public_access_confirmed: sourceReviewed,
        review_notes: notes,
      });
      setAttestations((previous) => ({ ...previous, [article.id]: false }));
      setReviewNotes((previous) => ({ ...previous, [article.id]: "" }));
      setArticleAudit(await api.newsArticleHistory(key, article.id).then((events) =>
        events.map((event) => ({ articleId: article.id, ...event })),
      ));
      setNotice(`Article ${decision === "approve" ? "approved with review metadata" : "rejected"}.`);
      await loadQueue(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Article review failed.");
    } finally { setBusyId(""); }
  }

  async function reReviewArticle(article: NewsArticle) {
    const notes = (reviewNotes[article.id] ?? "").trim();
    if (!attestations[article.id] || notes.length < 10) return;
    setBusyId(article.id); setError(""); setNotice("");
    try {
      await api.reReviewNewsArticle(key, article.id, {
        source_type: sourceTypes[article.id] ?? article.source_type,
        correction_status: correctionStatuses[article.id] ?? article.correction_status,
        source_reviewed: true,
        public_access_confirmed: true,
        review_notes: notes,
      });
      setAttestations((previous) => ({ ...previous, [article.id]: false }));
      setReviewNotes((previous) => ({ ...previous, [article.id]: "" }));
      setArticleAudit(await api.newsArticleHistory(key, article.id).then((events) =>
        events.map((event) => ({ articleId: article.id, ...event })),
      ));
      setNotice("Source classification/correction status was re-reviewed and audited.");
      await loadQueue(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Source re-review failed.");
    } finally { setBusyId(""); }
  }

  async function decideClaim(item: NewsReviewQueueItem) {
    const decision = claimDecisions[item.id];
    const notes = (claimNotes[item.id] ?? "").trim();
    if (!decision || notes.length < 10) return;
    setBusyId(item.id); setError(""); setNotice("");
    try {
      await api.decideNewsClaimReview(
        key,
        item.id,
        decision,
        notes,
      );
      setAudit(await api.newsReviewHistory(key, item.id));
      setNotice("Reviewer decision recorded separately from the automated assessment.");
      await loadQueue(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Claim review decision failed.");
    } finally { setBusyId(""); }
  }

  return <>
    <PageHeading eyebrow="SOURCE GOVERNANCE" title="News evidence review" description="Manually ingest permitted excerpts or fetch configured RSS/Atom feeds. Every new article stays pending until an authorized curator checks provenance, access, source class, and corrections." action={<ButtonLink to="/news" secondary><FileText size={14} />News verification</ButtonLink>} />
    <Panel className="mb-5 p-5">
      <div className="flex flex-wrap items-end gap-3">
        <label className="min-w-[260px] flex-1 text-xs text-slate-400">Curator API key<input type="password" autoComplete="new-password" value={key} onChange={(event) => setKey(event.target.value)} className={fieldClass} placeholder="Used in memory for this page only" /></label>
        <button type="button" disabled={!key || busy} onClick={() => loadQueue()} className="inline-flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.04] px-4 py-2.5 text-xs text-slate-200 hover:bg-white/[0.08] disabled:opacity-40"><RefreshCw size={14} />Load review queue</button>
      </div>
      <p className="mt-3 text-[10px] leading-5 text-slate-600">{curatorKeyHelp} Feed retrieval only requests operator-configured allowlisted feed URLs; arbitrary URLs and redirects are not fetched. Reviewers use a shared curator role, not individual accounts.</p>
    </Panel>
    {error && <div className="mb-4"><ErrorMessage>{error}</ErrorMessage></div>}
    {notice && <div role="status" className="mb-4 rounded-xl border border-mint/15 bg-mint/[0.045] px-4 py-3 text-xs text-mint">{notice}</div>}
    <div className="grid items-start gap-5 xl:grid-cols-2">
      <div className="space-y-5">
        <Panel className="p-5">
          <p className="text-sm font-medium text-white">Configured public feeds</p>
          <p className="mt-1 text-xs leading-5 text-slate-500">The server configuration is empty by default. Each fetch stores feed excerpts as pending articles and headline-only entries in the News Discovery Queue; it never visits linked article pages.</p>
          {feeds === null ? <p className="mt-3 text-xs text-slate-600">Load curator data to view configured feeds.</p> : feeds.length ? <div className="mt-3 space-y-2">{feeds.map((feed) => <div key={feed.id} className="rounded-lg border border-white/[0.06] p-3"><p className="text-xs font-medium text-slate-200">{feed.name} · {feed.source_type.replaceAll("_", " ")}</p><a href={feed.url} target="_blank" rel="noreferrer" className="mt-1 block break-all text-[10px] text-cyan">{feed.url}</a>{feed.terms_url && <a href={feed.terms_url} target="_blank" rel="noreferrer" className="mt-1 block text-[10px] text-slate-500">Feed terms</a>}<button type="button" disabled={!key || busyId === feed.id} onClick={() => ingestFeed(feed)} className="mt-3 rounded-lg bg-cyan px-3 py-2 text-[10px] font-semibold text-ink disabled:opacity-40">{busyId === feed.id ? "Fetching…" : "Fetch feed to pending queue"}</button></div>)}</div> : <EmptyState title="No feed source is configured" detail="Configure NEWS_FEED_SOURCES_JSON and NEWS_FEED_ALLOWED_HOSTS on the backend; a source is never inferred or invented." />}
        </Panel>
        <Panel className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-white">News Discovery Queue</p>
              <p className="mt-1 text-xs leading-5 text-slate-500">Headline-only feed candidates (never used as evidence). Open the original official URL manually, paste only a permitted excerpt, and send it to Pending source review for human approval.</p>
            </div>
            <Clock3 size={16} className="shrink-0 text-amber-200" />
          </div>
          {discoveries === null ? <EmptyState title="Load the discovery queue" detail="Headline-only RSS items (such as PIB releases) wait here with original URLs and discovery timestamps." /> : discoveries.length ? <div className="max-h-[540px] space-y-3 overflow-y-auto pr-1">{discoveries.map((candidate) => (
            <div key={candidate.id} className="rounded-lg border border-amber-200/15 bg-amber-100/[0.015] p-3.5">
              <div className="flex flex-wrap justify-between gap-2">
                <p className="text-xs font-medium leading-5 text-slate-200">{candidate.title}</p>
                <span className="shrink-0 rounded-full border border-amber-200/20 bg-amber-100/[0.05] px-2 py-0.5 text-[10px] text-amber-200">{candidate.review_status} · discovery only</span>
              </div>
              <p className="mt-1 text-[10px] text-slate-500">{candidate.source_name} ({candidate.feed_id}) · discovered {new Date(candidate.discovered_at).toLocaleString()} · published {candidate.publication_timestamp ? new Date(candidate.publication_timestamp).toLocaleString() : "not supplied"}</p>
              <a href={candidate.source_url} target="_blank" rel="noreferrer" className="mt-1.5 inline-flex items-center gap-1 break-all text-[10px] text-cyan hover:text-white">Open official source manually <ExternalLink size={11} /></a>
              <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
                <label className="text-[10px] text-slate-500">Source class<select value={discoveryTypes[candidate.id] ?? candidate.source_type} onChange={(event) => setDiscoveryTypes({ ...discoveryTypes, [candidate.id]: event.target.value as NewsArticle["source_type"] })} className={fieldClass}>{classifications.map((type) => <option key={type} value={type}>{type.replaceAll("_", " ")}</option>)}</select></label>
                <label className="text-[10px] text-slate-500">Publication date (optional)<input type="datetime-local" value={discoveryDates[candidate.id] ?? ""} onChange={(event) => setDiscoveryDates({ ...discoveryDates, [candidate.id]: event.target.value })} className={fieldClass} /></label>
              </div>
              <label className="mt-2 block text-[10px] text-slate-500">Permitted excerpt (max 4,000 chars)<textarea rows={3} maxLength={4000} value={discoveryExcerpts[candidate.id] ?? ""} onChange={(event) => setDiscoveryExcerpts({ ...discoveryExcerpts, [candidate.id]: event.target.value })} placeholder="Paste a permitted excerpt after manually reviewing the official URL…" className={fieldClass} /></label>
              <input type="text" maxLength={2000} value={discoveryNotes[candidate.id] ?? ""} onChange={(event) => setDiscoveryNotes({ ...discoveryNotes, [candidate.id]: event.target.value })} placeholder="Optional note (required, min 5 chars, if dismissing)" className={fieldClass} />
              <div className="mt-2.5 flex flex-wrap gap-2">
                <button type="button" disabled={!key || (discoveryExcerpts[candidate.id] ?? "").trim().length < 3 || busyId === candidate.id} onClick={() => enrichDiscovery(candidate)} className="inline-flex items-center gap-1.5 rounded-lg bg-cyan px-3 py-2 text-[10px] font-semibold text-ink disabled:opacity-40"><FileText size={12} />{busyId === candidate.id ? "Saving…" : "Add excerpt to pending review"}</button>
                <button type="button" disabled={!key || (discoveryNotes[candidate.id] ?? "").trim().length < 5 || busyId === candidate.id} onClick={() => dismissDiscovery(candidate)} className="rounded-lg border border-white/10 px-3 py-2 text-[10px] text-slate-400 hover:text-rose-200 disabled:opacity-40">Dismiss</button>
              </div>
            </div>
          ))}</div> : <EmptyState title="No pending discovery candidates" detail="Fetch a configured headline-only feed (such as PIB) to populate discovery candidates here." />}
        </Panel>
        <Panel className="p-5">
          <p className="text-sm font-medium text-white">Manual article evidence</p>
          <p className="mt-1 text-xs leading-5 text-slate-500">Enter only a permitted short excerpt or summary; do not paste full copyrighted articles. The URL is stored as provenance but never fetched.</p>
          <form onSubmit={addManualArticle} className="mt-4 space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-[10px] text-slate-400">Source name<input required minLength={2} maxLength={255} value={manual.source_name} onChange={(event) => setManual({ ...manual, source_name: event.target.value })} className={fieldClass} /></label>
              <label className="text-[10px] text-slate-400">Source class<select value={manual.source_type} onChange={(event) => setManual({ ...manual, source_type: event.target.value as NewsArticle["source_type"] })} className={fieldClass}>{classifications.map((type) => <option key={type} value={type}>{type.replaceAll("_", " ")}</option>)}</select></label>
              <label className="text-[10px] text-slate-400 sm:col-span-2">Original HTTPS URL<input required type="url" maxLength={2048} value={manual.source_url} onChange={(event) => setManual({ ...manual, source_url: event.target.value })} className={fieldClass} placeholder="https://public-source.example/article" /></label>
              <label className="text-[10px] text-slate-400 sm:col-span-2">Article title<input required minLength={3} maxLength={1000} value={manual.title} onChange={(event) => setManual({ ...manual, title: event.target.value })} className={fieldClass} /></label>
              <label className="text-[10px] text-slate-400">Publication time<input type="datetime-local" value={manual.publication_timestamp} onChange={(event) => setManual({ ...manual, publication_timestamp: event.target.value })} className={fieldClass} /></label>
            </div>
            <label className="block text-[10px] text-slate-400">Permitted excerpt or curator summary · max 4,000 characters<textarea required minLength={3} maxLength={4000} rows={4} value={manual.content} onChange={(event) => setManual({ ...manual, content: event.target.value })} className={fieldClass} /></label>
            <button type="submit" disabled={!key || busy || manual.content.trim().length < 3} className="inline-flex items-center gap-2 rounded-lg bg-cyan px-4 py-2.5 text-xs font-semibold text-ink disabled:opacity-40"><FileText size={14} />Add as pending evidence</button>
          </form>
        </Panel>
      </div>
      <div className="space-y-5">
        <Panel className="p-5">
          <div className="mb-4 flex items-center justify-between"><div><p className="text-sm font-medium text-white">Pending source review</p><p className="mt-1 text-xs text-slate-500">No article enters retrieval before approval; corrected/retracted articles remain excluded.</p></div><Clock3 size={16} className="text-amber-200" /></div>
          {articles === null ? <EmptyState title="Load the curator queue" detail="Pending RSS and manual articles appear here with hashes, dates, and original source URLs." /> : articles.length ? <div className="space-y-3">{articles.map((article) => <div key={article.id} className="rounded-lg border border-white/[0.07] p-4">
            <div className="flex flex-wrap justify-between gap-2"><p className="text-xs font-medium text-slate-200">{article.title}</p><span className="text-[10px] text-amber-200">{article.review_status}</span></div>
            <p className="mt-1 text-[10px] text-slate-500">{article.source_name} · {article.source_type.replaceAll("_", " ")} · {article.ingestion_method}</p>
            <a href={article.source_url} target="_blank" rel="noreferrer" className="mt-1 block break-all text-[10px] text-cyan">{article.source_url}</a>
            <p className="mt-1 text-[10px] text-slate-500">Published {article.publication_timestamp ? new Date(article.publication_timestamp).toLocaleString() : "not supplied"} · retrieved {new Date(article.retrieval_timestamp).toLocaleString()}</p>
            <details className="mt-2"><summary className="cursor-pointer text-[10px] text-slate-400">Compare excerpt and content hash</summary><p className="mt-2 whitespace-pre-wrap text-xs leading-5 text-slate-300">{article.content}</p><p className="mt-2 break-all text-[9px] text-slate-600">SHA-256 · {article.content_hash}</p></details>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              <label className="text-[10px] text-slate-500">Reviewer source classification<select value={sourceTypes[article.id] ?? article.source_type} onChange={(event) => setSourceTypes({ ...sourceTypes, [article.id]: event.target.value as NewsArticle["source_type"] })} className={fieldClass}>{classifications.map((type) => <option key={type} value={type}>{type.replaceAll("_", " ")}</option>)}</select></label>
              <label className="text-[10px] text-slate-500">Correction status<select value={correctionStatuses[article.id] ?? article.correction_status} onChange={(event) => setCorrectionStatuses({ ...correctionStatuses, [article.id]: event.target.value as NewsArticle["correction_status"] })} className={fieldClass}>{corrections.map((status) => <option key={status} value={status}>{status.replaceAll("_", " ")}</option>)}</select></label>
            </div>
            <label className="mt-2 flex items-start gap-2 text-[10px] leading-4 text-slate-400"><input type="checkbox" checked={Boolean(attestations[article.id])} onChange={(event) => setAttestations({ ...attestations, [article.id]: event.target.checked })} className="mt-0.5" />I independently checked the original source, public/legal access, and correction status.</label>
            <textarea rows={2} minLength={10} value={reviewNotes[article.id] ?? ""} onChange={(event) => setReviewNotes({ ...reviewNotes, [article.id]: event.target.value })} placeholder="Review notes (at least 10 characters)" className={fieldClass} />
            <div className="mt-2 flex gap-2"><button type="button" disabled={!key || !attestations[article.id] || (reviewNotes[article.id] ?? "").trim().length < 10 || busyId === article.id} onClick={() => decideArticle(article, "approve")} className="inline-flex items-center gap-1.5 rounded-lg bg-mint px-3 py-2 text-[10px] font-semibold text-ink disabled:opacity-40"><ShieldCheck size={12} />Approve</button><button type="button" disabled={!key || (reviewNotes[article.id] ?? "").trim().length < 10 || busyId === article.id} onClick={() => decideArticle(article, "reject")} className="rounded-lg border border-rose-300/20 px-3 py-2 text-[10px] text-rose-200 disabled:opacity-40">Reject</button></div>
          </div>)}</div> : <EmptyState title="No pending articles" detail="New items from configured feeds or manual ingestion will wait here for human review." />}
        </Panel>
        {articleAudit && <Panel className="p-5"><p className="text-sm font-medium text-white">Source decision audit history</p>{articleAudit.map((event, index) => <p key={`${event.articleId}-${event.action}-${index}`} className="mt-2 text-[10px] text-slate-500">{event.articleId.slice(0, 8)} · {event.action} · {new Date(event.created_at).toLocaleString()}</p>)}</Panel>}
        <Panel className="p-5">
          <p className="text-sm font-medium text-white">Approved news sources</p>
          <p className="mt-1 text-xs text-slate-500">Re-review source class or corrections when new information appears. Corrected, retracted, and unknown records are excluded from claim retrieval.</p>
          {approvedArticles === null ? <p className="mt-3 text-xs text-slate-600">Load curator data to view approved articles.</p> : approvedArticles.length ? <div className="mt-3 space-y-3">{approvedArticles.map((article) => <div key={article.id} className="rounded-lg border border-white/[0.06] p-3">
            <p className="text-xs font-medium text-slate-200">{article.title}</p><p className="mt-1 text-[10px] text-slate-500">{article.source_name} · current class: {article.source_type.replaceAll("_", " ")} · correction: {article.correction_status.replaceAll("_", " ")}</p>
            <div className="mt-2 grid gap-2 sm:grid-cols-2"><select aria-label={`Source type for ${article.title}`} value={sourceTypes[article.id] ?? article.source_type} onChange={(event) => setSourceTypes({ ...sourceTypes, [article.id]: event.target.value as NewsArticle["source_type"] })} className={fieldClass}>{classifications.map((type) => <option key={type} value={type}>{type.replaceAll("_", " ")}</option>)}</select><select aria-label={`Correction status for ${article.title}`} value={correctionStatuses[article.id] ?? article.correction_status} onChange={(event) => setCorrectionStatuses({ ...correctionStatuses, [article.id]: event.target.value as NewsArticle["correction_status"] })} className={fieldClass}>{corrections.map((status) => <option key={status} value={status}>{status.replaceAll("_", " ")}</option>)}</select></div>
            <label className="mt-2 flex items-start gap-2 text-[10px] leading-4 text-slate-400"><input type="checkbox" checked={Boolean(attestations[article.id])} onChange={(event) => setAttestations({ ...attestations, [article.id]: event.target.checked })} className="mt-0.5" />I rechecked this source and its public-access/correction status.</label>
            <textarea rows={2} minLength={10} value={reviewNotes[article.id] ?? ""} onChange={(event) => setReviewNotes({ ...reviewNotes, [article.id]: event.target.value })} placeholder="Re-review rationale (at least 10 characters)" className={fieldClass} />
            <button type="button" disabled={!key || !attestations[article.id] || (reviewNotes[article.id] ?? "").trim().length < 10 || busyId === article.id} onClick={() => reReviewArticle(article)} className="mt-2 rounded-lg border border-cyan/20 px-3 py-2 text-[10px] text-cyan disabled:opacity-40">Record re-review</button>
          </div>)}</div> : <EmptyState title="No approved news articles" detail="Only curator-approved articles are listed. No feed data is bundled." />}
        </Panel>
        <Panel className="p-5">
          <div className="mb-4 flex items-center justify-between"><div><p className="text-sm font-medium text-white">Claim review queue</p><p className="mt-1 text-xs text-slate-500">Human decisions are retained separately from model output and audited.</p></div><CheckCircle2 size={16} className="text-cyan" /></div>
          {claims === null ? <p className="text-xs text-slate-600">Load the curator queue to retrieve claim-review requests.</p> : claims.length ? <div className="space-y-3">{claims.map((item) => <div key={item.id} className="rounded-lg border border-white/[0.07] p-4">
            <p className="text-xs leading-5 text-slate-200">{item.claim_text}</p><p className="mt-1 text-[10px] text-slate-500">Automated outcome: {item.automated_assessment.verdict} · {item.automated_assessment.explanation}</p>
            {item.automated_assessment.evidence.map((evidence, index) => <div key={`${item.id}-${index}`} className="mt-2 rounded-md bg-white/[0.02] p-2 text-[10px] text-slate-400"><p>{evidence.citation?.authority} · {evidence.citation?.source_type?.replaceAll("_", " ")} · published {evidence.citation?.published_at ? new Date(evidence.citation.published_at).toLocaleDateString() : "date unknown"}</p><p className="mt-1 line-clamp-3">{evidence.citation?.snippet}</p></div>)}
            <div className="mt-3 grid gap-2 sm:grid-cols-[1fr_2fr]"><select aria-label="Reviewer decision" value={claimDecisions[item.id] ?? ""} onChange={(event) => setClaimDecisions({ ...claimDecisions, [item.id]: event.target.value as ClaimDecision })} className={fieldClass}><option value="">Select decision</option><option value="supported">Supported</option><option value="contradicted">Contradicted</option><option value="insufficient">Insufficient</option><option value="needs_more_evidence">Needs more evidence</option></select><textarea rows={2} minLength={10} value={claimNotes[item.id] ?? ""} onChange={(event) => setClaimNotes({ ...claimNotes, [item.id]: event.target.value })} placeholder="Reviewer rationale (at least 10 characters)" className={fieldClass} /></div>
            <button type="button" disabled={!key || !claimDecisions[item.id] || (claimNotes[item.id] ?? "").trim().length < 10 || busyId === item.id} onClick={() => decideClaim(item)} className="mt-2 rounded-lg border border-cyan/20 bg-cyan/[0.07] px-3 py-2 text-[10px] text-cyan disabled:opacity-40">{busyId === item.id ? "Recording…" : "Record human decision"}</button>
          </div>)}</div> : <EmptyState title="No open claim reviews" detail="Users can request review from a saved news assessment. Completed decisions remain in the audit history." />}
          {audit && <div className="mt-4 border-t border-white/[0.06] pt-3"><p className="text-xs font-medium text-white">Recent reviewer audit</p>{audit.map((item, index) => <p key={`${item.action}-${index}`} className="mt-1 text-[10px] text-slate-500">{item.action} · {new Date(item.created_at).toLocaleString()} · {String(item.details.decision ?? "request logged")}</p>)}</div>}
        </Panel>
        <Panel className="p-5">
          <div className="mb-4 flex items-center justify-between"><div><p className="text-sm font-medium text-white">Completed Reviews</p><p className="mt-1 text-xs text-slate-500">Persisted human decisions and audit trails loaded from the database. Original AI assessments remain unchanged.</p></div><ShieldCheck size={16} className="text-mint" /></div>
          {completedClaims === null ? <p className="text-xs text-slate-600">Load curator data to view completed claim reviews and audit history.</p> : completedClaims.length ? <div className="space-y-3">{completedClaims.map((item) => <div key={item.id} className="rounded-lg border border-mint/15 bg-mint/[0.02] p-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <p className="text-xs font-medium leading-5 text-slate-200">{item.claim_text}</p>
              <span className="rounded-full border border-mint/20 bg-mint/10 px-2.5 py-0.5 text-[10px] text-mint">Human: {(item.reviewer_decision ?? "recorded").replaceAll("_", " ")}</span>
            </div>
            <div className="mt-2 rounded-md border border-white/[0.06] bg-black/15 p-2.5 text-[10px] text-slate-400">
              <p className="font-medium text-slate-300">Original AI assessment (unchanged)</p>
              <p className="mt-1">Report verdict: {item.original_report_verdict ?? "unavailable"} · Claim verdict: {(item.automated_assessment?.verdict ?? "unavailable").replaceAll("_", " ")}</p>
              {item.automated_assessment?.explanation && <p className="mt-1 text-slate-500">{item.automated_assessment.explanation}</p>}
            </div>
            <div className="mt-2 rounded-md border border-mint/10 bg-black/15 p-2.5 text-[10px] text-slate-300">
              <p className="font-medium text-mint">Human reviewer decision</p>
              <p className="mt-1">Decision: {(item.reviewer_decision ?? "unavailable").replaceAll("_", " ")} · Reviewer: {item.reviewed_by ?? "curator"} · Reviewed: {item.reviewed_at ? new Date(item.reviewed_at).toLocaleString() : "timestamp unavailable"}</p>
              {item.reviewer_notes && <p className="mt-1 whitespace-pre-wrap text-slate-400">Notes: {item.reviewer_notes}</p>}
            </div>
            {(item.automated_assessment?.evidence?.length ?? 0) > 0 && <div className="mt-2 space-y-2">
              <p className="text-[10px] font-medium uppercase tracking-wider text-slate-500">Linked evidence</p>
              {item.automated_assessment.evidence.map((evidence, index) => (
                <div key={`${item.id}-ev-${index}`} className="rounded-md bg-white/[0.02] p-2 text-[10px] text-slate-400">
                  <p>{evidence.citation?.authority ?? "Approved source"} · {evidence.citation?.source_type?.replaceAll("_", " ") ?? "source"} · published {evidence.citation?.published_at ? new Date(evidence.citation.published_at).toLocaleDateString() : "date unknown"}</p>
                  {(evidence.citation?.content_sha256 ?? evidence.citation?.document_sha256) && <p className="mt-1 break-all text-[9px] text-slate-600">SHA-256 · {evidence.citation?.content_sha256 ?? evidence.citation?.document_sha256}</p>}
                  {evidence.citation?.snippet && <blockquote className="mt-1 border-l border-cyan/25 pl-2 text-slate-400">{evidence.citation.snippet}</blockquote>}
                  {evidence.citation?.source_url && <a href={evidence.citation.source_url} target="_blank" rel="noreferrer" className="mt-1 inline-block break-all text-cyan hover:text-white">{evidence.citation.source_url}</a>}
                </div>
              ))}
            </div>}
            <div className="mt-2 border-t border-white/[0.06] pt-2">
              <p className="text-[10px] font-medium uppercase tracking-wider text-slate-500">Audit history</p>
              {(item.audit_history?.length ?? 0) > 0 ? item.audit_history!.map((event, index) => (
                <p key={`${item.id}-audit-${event.action}-${index}`} className="mt-1 text-[10px] text-slate-500">
                  {event.action} · {new Date(event.created_at).toLocaleString()}{event.details.decision ? ` · ${String(event.details.decision).replaceAll("_", " ")}` : ""}
                </p>
              )) : <p className="mt-1 text-[10px] text-slate-600">No audit events found for this review record.</p>}
            </div>
          </div>)}</div> : <EmptyState title="No completed claim reviews" detail="Completed curator decisions will stay listed here with linked evidence and audit history after page refreshes." />}
        </Panel>
      </div>
    </div>
  </>;
}
