import { motion, useReducedMotion } from "framer-motion";
import {
  Activity, ArrowDownToLine, ArrowRight, BadgeCheck, CheckCircle2, CircleHelp,
  FileText, Link2, ShieldAlert, ShieldCheck,
} from "lucide-react";
import { useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import { useState } from "react";
import { api } from "./api";
import type { EvidenceItem, Verdict } from "./types";
import {
  BrandMark,
  DefenceHeader,
  DefenceSidebar,
  EvidenceStatusBadge,
  IntelligenceCard,
  TacticalButton,
  TacticalCard,
  ThemeToggle,
  useDefenceTheme,
} from "./components/DefenceUI";
import { Link } from "react-router-dom";

export {
  BrandMark,
  DefenceHeader,
  DefenceSidebar,
  EvidenceStatusBadge,
  IntelligenceCard,
  TacticalButton,
  TacticalCard,
  ThemeToggle,
  useDefenceTheme,
};

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <Link to="/" className="flex items-center gap-2.5">
      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-line bg-panel">
        <BrandMark size={20} />
      </span>
      {!compact ? (
        <span className="min-w-0">
          <span className="flex items-center gap-1.5 text-[13px] font-bold tracking-[0.14em] text-[var(--text-primary)]">
            VAJRA-NET
            <span className="rounded border border-line bg-nav px-1.5 py-0.5 font-mono text-[9px] font-bold tracking-[0.1em] text-[var(--accent-primary)]">
              AI
            </span>
          </span>
          <span className="mt-0.5 block font-mono text-[9px] tracking-[0.18em] text-[var(--text-muted)]">
            DEFENCE INTELLIGENCE
          </span>
        </span>
      ) : (
        <span className="text-xs font-bold tracking-[0.14em] text-[var(--text-primary)]">
          VAJRA-NET <span className="text-[var(--accent-primary)]">AI</span>
        </span>
      )}
    </Link>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [theme, toggleTheme] = useDefenceTheme();
  const location = useLocation();
  const prefersReducedMotion = useReducedMotion();

  return (
    <div className="workspace-grid-bg min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-cta focus:px-4 focus:py-2 focus:text-xs focus:font-semibold focus:text-[var(--accent-cta-text)]"
      >
        Skip to main content
      </a>

      <DefenceHeader
        theme={theme}
        onToggleTheme={toggleTheme}
        mobileOpen={mobileOpen}
        onToggleMobile={() => setMobileOpen((open) => !open)}
      />

      <DefenceSidebar mobileOpen={mobileOpen} onCloseMobile={() => setMobileOpen(false)} />

      <div className="lg:pl-[78px]">
        <main id="main-content" className="mx-auto max-w-[1400px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <motion.div
            key={location.pathname}
            initial={prefersReducedMotion ? false : { opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.16 }}
          >
            {children}
          </motion.div>
        </main>
      </div>
    </div>
  );
}

export function PageHeading({ eyebrow, title, description, action }: { eyebrow: string; title: string; description: string; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5">
      <div>
        <p className="eyebrow mb-1.5">{eyebrow}</p>
        <h1 className="text-xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-2xl">{title}</h1>
        <p className="mt-1.5 max-w-2xl text-xs leading-5 text-[var(--text-muted)] sm:text-sm sm:leading-6">{description}</p>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function Panel({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`tactical-panel ${className}`}>{children}</section>;
}

export function StatusBadge({ verdict }: { verdict: Verdict }) {
  return <EvidenceStatusBadge verdict={verdict} />;
}

export function EvidenceCard({ item }: { item: EvidenceItem }) {
  const tone = item.status === "supported"
    ? "border-mint/35"
    : item.status === "discrepancy"
      ? "border-danger/40"
      : "border-amber-astra/40";
  return (
    <div className={`rounded-lg border ${tone} bg-[var(--bg-inset)] p-4`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold text-[var(--text-primary)]">{item.label}</span>
        <span
          className={`rounded px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider ${
            item.status === "supported"
              ? "status-supported"
              : item.status === "discrepancy"
                ? "status-discrepancy"
                : "status-insufficient"
          }`}
        >
          {item.status}
        </span>
      </div>
      <p className="mt-2 break-words text-xs leading-5 text-[var(--text-muted)]">{item.explanation}</p>
      <div className="mt-3 grid gap-2 text-xs sm:grid-cols-2">
        <div className="rounded-lg border border-line bg-panel p-3">
          <span className="mb-1 block font-mono text-[10px] uppercase tracking-wider text-[var(--text-muted)]">Uploaded document</span>
          <span className="break-words text-[var(--text-primary)]">{item.submitted_values.join(" · ")}</span>
        </div>
        <div className="rounded-lg border border-line bg-panel p-3">
          <span className="mb-1 block font-mono text-[10px] uppercase tracking-wider text-[var(--text-muted)]">Reference record</span>
          <span className="break-words text-[var(--text-primary)]">{item.reference_values.join(" · ") || "No comparable reference"}</span>
        </div>
      </div>
      {item.citation && (
        <a
          className="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-[var(--accent-primary)] hover:underline"
          href={item.citation.source_url}
          target="_blank"
          rel="noreferrer"
        >
          <Link2 size={13} />
          {item.citation.authority} · {item.citation.title}
          <ArrowRight size={12} />
        </a>
      )}
      {item.nli_assessment && (
        <p className="mt-2 font-mono text-[10px] text-[var(--text-muted)]">
          NLI: {item.nli_assessment.method === "pretrained_nli"
            ? `${item.nli_assessment.label} · raw score ${item.nli_assessment.confidence?.toFixed(3)} (uncalibrated)`
            : item.nli_assessment.method === "inference_error"
              ? `inference failed (${item.nli_assessment.error_type ?? "unknown error"}); insufficient`
              : item.nli_assessment.method === "unavailable"
                ? "model unavailable; no NLI decision"
                : "not run; deterministic field comparison"}
          {item.retrieval_similarity !== null && item.retrieval_similarity !== undefined && ` · rank ${item.retrieval_similarity.toFixed(3)}`}
        </p>
      )}
      {item.citation?.snippet && (
        <details className="mt-3 rounded-lg border border-line bg-panel p-3">
          <summary className="cursor-pointer text-xs font-medium text-[var(--text-secondary)]">
            View cited passage · page {item.citation.page_number ?? "—"}
          </summary>
          <blockquote className="mt-3 whitespace-pre-wrap border-l-2 border-[var(--accent-primary)] pl-3 text-xs leading-5 text-[var(--text-secondary)]">
            {item.citation.snippet}
          </blockquote>
          {item.citation.document_url && item.citation.reference_version_id && (
            <div className="mt-3">
              <p className="mb-2 font-mono text-[10px] text-[var(--text-muted)]">
                Human-reviewed reference PDF · SHA-256 {item.citation.document_sha256}
              </p>
              <iframe
                title={`Approved source document, page ${item.citation.page_number ?? 1}`}
                src={api.sourceDocumentUrl(item.citation.reference_version_id)}
                loading="lazy"
                referrerPolicy="no-referrer"
                sandbox=""
                className="h-72 w-full rounded-lg border border-line bg-white"
              />
            </div>
          )}
        </details>
      )}
    </div>
  );
}

export function MetricCard({
  label,
  value,
  note,
  icon: Icon,
  tone = "cyan",
}: {
  label: string;
  value: string;
  note: string;
  icon: typeof FileText;
  tone?: "cyan" | "mint" | "astra" | "amber";
}) {
  const iconTone =
    tone === "mint"
      ? "border-mint/35 bg-mint/10 text-[var(--status-success)]"
      : tone === "astra"
        ? "border-line bg-elevated text-[var(--accent-primary)]"
        : tone === "amber"
          ? "border-amber-astra/40 bg-amber-astra/10 text-[var(--status-warning)]"
          : "border-line bg-elevated text-[var(--accent-primary)]";

  return (
    <section className="tactical-panel tactical-panel-interactive flex h-full flex-col justify-between p-4 sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-mono text-[10px] uppercase tracking-wider text-[var(--text-muted)]">{label}</p>
          <p className="mt-2 text-2xl font-semibold tracking-tight text-[var(--text-primary)] tabular-nums sm:text-[28px]">
            {value}
          </p>
        </div>
        <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-lg border ${iconTone}`}>
          <Icon size={17} />
        </span>
      </div>
      <p className="mt-3 border-t border-line pt-2.5 text-[11px] text-[var(--text-muted)]">{note}</p>
    </section>
  );
}

export function EmptyState({
  icon: Icon = FileText,
  title,
  detail,
  action,
}: {
  icon?: typeof FileText;
  title: string;
  detail: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center px-6 py-10 text-center">
      <div className="grid h-11 w-11 place-items-center rounded-lg border border-line bg-[var(--bg-inset)] text-[var(--text-muted)]">
        <Icon size={20} />
      </div>
      <h3 className="mt-3.5 text-sm font-semibold text-[var(--text-primary)]">{title}</h3>
      <p className="mt-1 max-w-sm text-xs leading-5 text-[var(--text-muted)]">{detail}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ButtonLink({ to, children, secondary = false }: { to: string; children: ReactNode; secondary?: boolean }) {
  return (
    <Link
      to={to}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold transition ${
        secondary
          ? "border border-line bg-panel text-[var(--text-primary)] hover:border-line-active"
          : "bg-cta text-[var(--accent-cta-text)] hover:opacity-90"
      }`}
    >
      {children}
    </Link>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="flex flex-col items-center justify-center gap-3 py-10 text-xs text-[var(--text-muted)]">
      <div className="flex items-center gap-2">
        <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-[var(--accent-primary)]/25 border-t-[var(--accent-primary)]" />
        <span className="font-mono text-[11px]">{label}</span>
      </div>
      <div className="w-full max-w-xs space-y-2">
        <div className="astra-skeleton h-2 w-full rounded" />
        <div className="astra-skeleton mx-auto h-2 w-2/3 rounded" />
      </div>
    </div>
  );
}

export function ErrorMessage({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="flex items-start gap-2.5 rounded-lg border border-danger/40 bg-danger/10 px-4 py-3 text-xs leading-5 text-danger">
      <ShieldAlert size={15} className="mt-0.5 shrink-0" />
      <div>{children}</div>
    </div>
  );
}

export function NoticeMessage({ children }: { children: ReactNode }) {
  return (
    <div role="status" className="status-supported flex items-start gap-2.5 rounded-lg border px-4 py-3 text-xs leading-5">
      <CheckCircle2 size={15} className="mt-0.5 shrink-0" />
      <div>{children}</div>
    </div>
  );
}

export function StatusLegend() {
  return (
    <div className="flex flex-wrap gap-3 text-[11px] text-[var(--text-muted)]">
      <span className="inline-flex items-center gap-1.5"><BadgeCheck size={13} className="text-[var(--status-success)]" />Matched evidence</span>
      <span className="inline-flex items-center gap-1.5"><ShieldAlert size={13} className="text-danger" />Discrepancy</span>
      <span className="inline-flex items-center gap-1.5"><CircleHelp size={13} className="text-[var(--status-warning)]" />Not covered</span>
    </div>
  );
}

export function FileName({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex min-w-0 items-center gap-2 truncate">
      <FileText size={14} className="shrink-0 text-[var(--accent-primary)]" />
      {children}
    </span>
  );
}

export function DownloadLink({ href, children, filename }: { href: string; children: ReactNode; filename?: string }) {
  return (
    <a download={filename ?? true} href={href} className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--accent-primary)] hover:underline">
      <ArrowDownToLine size={14} />
      {children}
    </a>
  );
}

export { ShieldCheck, Activity };
