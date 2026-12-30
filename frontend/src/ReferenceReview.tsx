import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { CheckCircle2, Clock3, Eye, FileCheck2, Fingerprint, History, ShieldCheck, UploadCloud } from "lucide-react";
import { api } from "./api";
import { ButtonLink, EmptyState, ErrorMessage, NoticeMessage, PageHeading, Panel } from "./components";
import type { ReferenceRecord } from "./types";

type MetadataForm = {
  authority: string;
  organization: string;
  recruitment_title: string;
  notification_number: string;
  publication_date: string;
  application_start_date: string;
  application_deadline: string;
  eligibility_requirements: string;
  age_requirements: string;
  educational_qualifications: string;
  application_links: string;
  source_url: string;
};

const initialMetadata: MetadataForm = {
  authority: "", organization: "", recruitment_title: "", notification_number: "",
  publication_date: "", application_start_date: "", application_deadline: "",
  eligibility_requirements: "", age_requirements: "", educational_qualifications: "",
  application_links: "", source_url: "",
};

const inputClass =
  "mt-1.5 w-full rounded-lg border border-line bg-[var(--bg-inset)] px-3 py-2 text-xs text-slate-200 placeholder:text-slate-500 focus:border-cta/60 focus:outline-none";

export default function ReferenceReview() {
  const [key, setKey] = useState("");
  const [metadata, setMetadata] = useState(initialMetadata);
  const [file, setFile] = useState<File | null>(null);
  const [queue, setQueue] = useState<ReferenceRecord[] | null>(null);
  const [approved, setApproved] = useState<ReferenceRecord[] | null>(null);
  const [versions, setVersions] = useState<Record<string, ReferenceRecord[]>>({});
  const [query, setQuery] = useState("");
  const [searchResults, setSearchResults] = useState<Array<Record<string, unknown>> | null>(null);
  const [sourceReviewed, setSourceReviewed] = useState(false);
  const [publicAccessConfirmed, setPublicAccessConfirmed] = useState(false);
  const [reviewNotes, setReviewNotes] = useState("");
  const [preview, setPreview] = useState<{ id: string; url: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [busyId, setBusyId] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview.url);
  }, [preview]);

  function update(field: keyof MetadataForm, value: string) {
    setMetadata((previous) => ({ ...previous, [field]: value }));
  }

  async function loadCatalog() {
    setError(""); setNotice(""); setBusy(true);
    try {
      const [pending, current] = await Promise.all([
        api.referenceQueue(key),
        api.approvedReferences(),
      ]);
      setQueue(pending);
      setApproved(current);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load the reference catalog.");
    } finally { setBusy(false); }
  }

  async function ingest(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setError(""); setNotice(""); setBusy(true);
    const body = {
      ...metadata,
      publication_date: metadata.publication_date || null,
      application_start_date: metadata.application_start_date || null,
      application_deadline: metadata.application_deadline || null,
      eligibility_requirements: metadata.eligibility_requirements || null,
      age_requirements: metadata.age_requirements || null,
      educational_qualifications: metadata.educational_qualifications || null,
      application_links: metadata.application_links.split(/\r?\n/).map((value) => value.trim()).filter(Boolean),
    };
    try {
      const created = await api.ingestReference(key, file, body);
      setNotice(`Reference ${created.reference_id}, version ${created.version}, is pending review. It is not used for verification yet.`);
      setFile(null);
      setMetadata(initialMetadata);
      await loadCatalog();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Reference ingestion failed.");
    } finally { setBusy(false); }
  }

  async function approve(record: ReferenceRecord) {
    if (!sourceReviewed || !publicAccessConfirmed || reviewNotes.trim().length < 10) return;
    setError(""); setNotice(""); setBusyId(record.id);
    try {
      const result = await api.approveReference(key, record.id, reviewNotes.trim());
      setNotice(`Approved version ${result.version} and indexed ${result.indexed_chunks} source chunk(s).`);
      await loadCatalog();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Approval failed.");
    } finally { setBusyId(""); }
  }

  async function showVersions(referenceId: string) {
    setError("");
    try {
      const history = await api.referenceVersions(key, referenceId);
      setVersions((current) => ({ ...current, [referenceId]: history }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load reference history.");
    }
  }

  async function previewDocument(record: ReferenceRecord) {
    setError("");
    try {
      const document = await api.pendingReferenceDocument(key, record.id);
      setPreview({ id: record.id, url: URL.createObjectURL(document) });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load the pending source PDF.");
    }
  }

  async function search(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      const result = await api.searchReferences(query, 5);
      setSearchResults(result.results);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Reference search failed.");
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="SOURCE GOVERNANCE"
        title="Reference review"
        description="Ingest public recruitment documents, inspect provenance, approve versions, and index only reviewed sources."
        action={<ButtonLink to="/dashboard" secondary><Fingerprint size={14} />Dashboard</ButtonLink>}
      />

      <Panel className="mb-5 p-5">
        <div className="flex flex-wrap items-end gap-3">
          <label className="min-w-[240px] flex-1 text-xs font-medium text-slate-300">
            Curator API key
            <input type="password" autoComplete="new-password" value={key} onChange={(event) => setKey(event.target.value)} className={inputClass} placeholder="Used in memory for this page only" />
          </label>
          <button type="button" disabled={!key || busy} onClick={loadCatalog} className="inline-flex items-center gap-2 rounded-xl border border-cyan/30 bg-cyan/10 px-4 py-2.5 text-xs font-semibold text-cyan transition hover:bg-cyan/15 disabled:opacity-40">
            <History size={14} /> Load review queue
          </button>
        </div>
        <p className="mt-3 text-[11px] leading-5 text-slate-500">
          The key is never persisted in browser storage. Approval requires independent source review and public-access attestation.
        </p>
      </Panel>

      {error && <div className="mb-5"><ErrorMessage>{error}</ErrorMessage></div>}
      {notice && <div className="mb-5"><NoticeMessage>{notice}</NoticeMessage></div>}

      <div className="grid items-start gap-5 xl:grid-cols-[.95fr_1.05fr]">
        <Panel className="p-5 sm:p-6">
          <div className="mb-5">
            <p className="text-sm font-semibold text-white">Ingest a public reference PDF</p>
            <p className="mt-1 text-xs leading-5 text-slate-400">
              Uploads remain pending and excluded from verification until an authorized curator approves them.
            </p>
          </div>
          <form onSubmit={ingest} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-[11px] text-slate-400">Issuing authority<input required minLength={2} maxLength={255} value={metadata.authority} onChange={(event) => update("authority", event.target.value)} className={inputClass} placeholder="As shown in the source" /></label>
              <label className="text-[11px] text-slate-400">Organization<input required minLength={2} maxLength={255} value={metadata.organization} onChange={(event) => update("organization", event.target.value)} className={inputClass} /></label>
              <label className="text-[11px] text-slate-400">Recruitment title<input required minLength={2} maxLength={500} value={metadata.recruitment_title} onChange={(event) => update("recruitment_title", event.target.value)} className={inputClass} /></label>
              <label className="text-[11px] text-slate-400">Notification number<input required value={metadata.notification_number} onChange={(event) => update("notification_number", event.target.value)} className={inputClass} /></label>
              <label className="text-[11px] text-slate-400">Publication date<input type="date" value={metadata.publication_date} onChange={(event) => update("publication_date", event.target.value)} className={inputClass} /></label>
              <label className="text-[11px] text-slate-400">Application start date<input value={metadata.application_start_date} onChange={(event) => update("application_start_date", event.target.value)} className={inputClass} placeholder="As published in notice" /></label>
              <label className="text-[11px] text-slate-400">Application deadline<input value={metadata.application_deadline} onChange={(event) => update("application_deadline", event.target.value)} className={inputClass} placeholder="As published in notice" /></label>
              <label className="text-[11px] text-slate-400">Source URL<input type="url" required value={metadata.source_url} onChange={(event) => update("source_url", event.target.value)} className={inputClass} placeholder="https://public-authority.example/notice" /></label>
            </div>
            <label className="block text-[11px] text-slate-400">Eligibility requirements<textarea rows={2} value={metadata.eligibility_requirements} onChange={(event) => update("eligibility_requirements", event.target.value)} className={inputClass} /></label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-[11px] text-slate-400">Age requirements<textarea rows={2} value={metadata.age_requirements} onChange={(event) => update("age_requirements", event.target.value)} className={inputClass} /></label>
              <label className="text-[11px] text-slate-400">Education<textarea rows={2} value={metadata.educational_qualifications} onChange={(event) => update("educational_qualifications", event.target.value)} className={inputClass} /></label>
            </div>
            <label className="block text-[11px] text-slate-400">Application links (one HTTPS URL per line)<textarea rows={2} value={metadata.application_links} onChange={(event) => update("application_links", event.target.value)} className={inputClass} /></label>
            <label className="flex cursor-pointer items-center gap-3 rounded-xl border border-dashed border-line px-3.5 py-3 text-xs text-slate-300 transition hover:border-cyan/40">
              <UploadCloud size={16} className="text-cyan" /><span className="min-w-0 flex-1 truncate">{file?.name ?? "Select source PDF (max 10 MB)"}</span>
              <input type="file" accept="application/pdf,.pdf" className="sr-only" onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
            </label>
            <button type="submit" disabled={!key || !file || busy} className="flex w-full items-center justify-center gap-2 rounded-lg bg-cta px-4 py-2.5 text-xs font-semibold text-[var(--accent-cta-text)] transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40">
              <FileCheck2 size={15} />{busy ? "Ingesting…" : "Create pending reference"}
            </button>
          </form>
        </Panel>

        <div className="space-y-5">
          <Panel className="p-5 sm:p-6">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <p className="text-sm font-semibold text-white">Pending human review</p>
                <p className="mt-1 text-xs text-slate-400">Pending entries are not searchable or used in verification.</p>
              </div>
              <Clock3 size={16} className="text-amber-astra" />
            </div>
            {queue === null ? (
              <EmptyState title="Load the curator queue" detail="Enter the configured curator key to retrieve pending items and version history." />
            ) : queue.length ? (
              <div className="space-y-3">
                {queue.map((record) => (
                  <div key={record.id} className="rounded-xl border border-line bg-white/[0.02] p-4">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-slate-200">{record.recruitment_title}</p>
                        <p className="mt-1 text-xs text-slate-400">{record.authority} · {record.notification_number} · v{record.version}</p>
                      </div>
                      <span className="rounded-full border border-amber-astra/30 bg-amber-astra/10 px-2.5 py-0.5 font-mono text-[10px] text-amber-astra">{record.review_status}</span>
                    </div>
                    <a href={record.source_url} target="_blank" rel="noreferrer" className="mt-2 block break-all text-[11px] text-cyan hover:underline">{record.source_url}</a>
                    <p className="mt-2 break-all font-mono text-[10px] text-slate-500">SHA-256 · {record.document_sha256}</p>
                    <button type="button" disabled={!key} onClick={() => previewDocument(record)} className="mt-2 inline-flex items-center gap-1.5 text-[11px] font-medium text-cyan hover:underline disabled:opacity-40"><Eye size={12} />Preview uploaded PDF</button>
                    {preview?.id === record.id && <iframe title={`Pending reference PDF version ${record.version}`} src={preview.url} referrerPolicy="no-referrer" sandbox="" className="mt-2 h-72 w-full rounded-xl border border-line bg-white" />}
                    <button type="button" onClick={() => showVersions(record.reference_id)} className="mt-3 inline-flex items-center gap-1.5 text-[11px] text-slate-400 hover:text-cyan"><History size={12} />Version history</button>
                    {versions[record.reference_id] && (
                      <div className="mt-2 space-y-1 border-l-2 border-line pl-3 font-mono text-[10px] text-slate-400">
                        {versions[record.reference_id].map((version) => <p key={version.id}>v{version.version} · {version.review_status} · {version.document_sha256.slice(0, 12)}</p>)}
                      </div>
                    )}
                    <div className="mt-3 space-y-2 border-t border-line pt-3">
                      <label className="flex items-start gap-2 text-[11px] leading-4 text-slate-300"><input type="checkbox" checked={sourceReviewed} onChange={(event) => setSourceReviewed(event.target.checked)} className="mt-0.5 rounded border-line bg-[var(--bg-inset)] text-cyan" />I independently reviewed the issuing authority and source URL.</label>
                      <label className="flex items-start gap-2 text-[11px] leading-4 text-slate-300"><input type="checkbox" checked={publicAccessConfirmed} onChange={(event) => setPublicAccessConfirmed(event.target.checked)} className="mt-0.5 rounded border-line bg-[var(--bg-inset)] text-cyan" />I confirmed this source is public and legally accessible.</label>
                      <textarea rows={2} minLength={10} value={reviewNotes} onChange={(event) => setReviewNotes(event.target.value)} placeholder="Review notes (required)" className={inputClass} />
                      <button type="button" disabled={!key || !sourceReviewed || !publicAccessConfirmed || reviewNotes.trim().length < 10 || busyId === record.id} onClick={() => approve(record)} className="inline-flex items-center gap-2 rounded-xl bg-mint px-3.5 py-2 text-[11px] font-semibold text-[var(--status-success-text)] transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"><CheckCircle2 size={13} />{busyId === record.id ? "Indexing…" : "Approve & index"}</button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState icon={ShieldCheck} title="No pending references" detail="Newly ingested documents appear here and remain excluded from search until approved." />
            )}
          </Panel>

          <Panel className="p-5 sm:p-6">
            <div className="mb-4">
              <p className="text-sm font-semibold text-white">Approved reference search</p>
              <p className="mt-1 text-xs text-slate-400">Only approved and indexed versions participate in retrieval.</p>
            </div>
            <form onSubmit={search} className="flex gap-2">
              <input required minLength={3} value={query} onChange={(event) => setQuery(event.target.value)} className={inputClass} placeholder="Search cited public reference passages" />
              <button className="mt-1.5 shrink-0 rounded-xl border border-cyan/30 bg-cyan/10 px-4 text-xs font-semibold text-cyan transition hover:bg-cyan/15">Search</button>
            </form>
            {searchResults && (
              <div className="mt-4 space-y-2">
                {searchResults.length ? searchResults.map((item, index) => (
                  <div key={String(item.chunk_id)} className="rounded-xl border border-line bg-white/[0.02] p-3">
                    <p className="text-xs font-semibold text-slate-200">{String(item.authority)} · {String(item.title)}</p>
                    <p className="mt-1 line-clamp-3 whitespace-pre-wrap text-[11px] leading-4 text-slate-400">{String(item.content)}</p>
                    <p className="mt-2 font-mono text-[10px] text-slate-500">Result {index + 1} · ranking score {Number(item.similarity).toFixed(3)} · page {String(item.page_number)}</p>
                  </div>
                )) : <p className="text-xs text-slate-500">No approved passage retrieved.</p>}
              </div>
            )}
          </Panel>

          <Panel className="p-5 sm:p-6">
            <div className="mb-3 flex items-center gap-2"><ShieldCheck size={15} className="text-mint" /><p className="text-sm font-semibold text-white">Approved versions</p></div>
            {approved === null ? (
              <p className="text-xs text-slate-500">Load the catalog to view approved entries.</p>
            ) : approved.length ? (
              <div className="space-y-2">
                {approved.map((record) => (
                  <div key={record.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-white/[0.02] px-3.5 py-2.5">
                    <span className="text-xs text-slate-200">{record.organization} · {record.recruitment_title} · v{record.version}</span>
                    <a href={record.source_url} target="_blank" rel="noreferrer" className="text-[11px] font-medium text-cyan hover:underline">Source</a>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState title="No approved records" detail="The catalog starts empty until a curator approves a source." />
            )}
          </Panel>
        </div>
      </div>
    </>
  );
}
