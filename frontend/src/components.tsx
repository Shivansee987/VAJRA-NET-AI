import { motion } from "framer-motion";
import {
  Activity, ArrowDownToLine, ArrowRight, BadgeCheck, CircleHelp, FileCheck2, FileText,
  Fingerprint, Globe2, LayoutDashboard, Link2, Menu, Shield, ShieldAlert, ShieldCheck, X,
} from "lucide-react";
import { Link, NavLink } from "react-router-dom";
import type { ReactNode } from "react";
import { useState } from "react";
import { api } from "./api";
import type { EvidenceItem, Verdict } from "./types";

const navigation = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { to: "/recruitment", label: "Recruitment check", icon: FileCheck2 },
  { to: "/website-risk", label: "Website risk", icon: Globe2 },
  { to: "/news", label: "News verification", icon: FileText },
  { to: "/analytics", label: "Advanced analytics", icon: Activity },
  { to: "/references", label: "Reference review", icon: ShieldCheck },
  { to: "/news-review", label: "News evidence review", icon: ShieldCheck },
  { to: "/reports", label: "Reports history", icon: Activity },
  { to: "/about", label: "About platform", icon: CircleHelp },
];

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  return (
    <div className="min-h-screen bg-ink text-slate-100">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[252px] flex-col border-r border-white/[0.07] bg-[#091520] lg:flex">
        <Brand />
        <div className="px-5 pt-9">
          <p className="eyebrow mb-3 px-3">WORKSPACE</p>
          <nav className="space-y-1">
            {navigation.map(({ to, label, icon: Icon }) => (
              <NavLink key={to} to={to} className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}>
                <Icon size={17} strokeWidth={1.7} />
                <span>{label}</span>
                {to === "/recruitment" && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-cyan" />}
              </NavLink>
            ))}
          </nav>
        </div>
        <div className="mt-auto p-5">
          <div className="rounded-xl border border-mint/15 bg-mint/[0.045] p-4">
            <div className="mb-2 flex items-center gap-2 text-mint">
              <ShieldCheck size={15} />
              <span className="text-[11px] font-semibold tracking-wide">EVIDENCE FIRST</span>
            </div>
            <p className="text-xs leading-relaxed text-slate-400">
              No official reference? No verified claim. Missing evidence is reported clearly.
            </p>
          </div>
          <div className="mt-4 flex items-center justify-between text-[10px] text-slate-600">
            <span>VAJRA-NET AI</span><span>FOUNDATION · 0.1</span>
          </div>
        </div>
      </aside>
      <div className="lg:pl-[252px]">
        <header className="sticky top-0 z-20 flex h-[68px] items-center justify-between border-b border-white/[0.07] bg-ink/90 px-5 backdrop-blur-xl sm:px-8">
          <div className="flex items-center gap-3 lg:hidden">
            <button type="button" className="grid h-8 w-8 place-items-center rounded-lg border border-white/10 text-slate-400" aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"} aria-expanded={mobileOpen} onClick={() => setMobileOpen((open) => !open)}>
              {mobileOpen ? <X size={16} /> : <Menu size={16} />}
            </button>
            <Brand compact />
          </div>
          <div className="hidden items-center gap-2 text-xs text-slate-500 sm:flex">
            <span className="h-1.5 w-1.5 rounded-full bg-mint" /> Local analysis environment
            <span className="text-slate-700">/</span> Public information only
          </div>
          <div className="ml-auto flex items-center gap-3">
            <span className="hidden text-[11px] text-slate-500 sm:inline">DEFENSIVE INTELLIGENCE</span>
            <span className="grid h-8 w-8 place-items-center rounded-lg border border-white/10 bg-white/[0.035] text-cyan"><Fingerprint size={16} /></span>
          </div>
        </header>
        {mobileOpen && <nav aria-label="Workspace navigation" className="absolute left-0 right-0 top-[68px] z-30 border-b border-white/[0.08] bg-[#091520] p-4 shadow-xl lg:hidden">
          {navigation.map(({ to, label, icon: Icon }) => <NavLink key={to} to={to} onClick={() => setMobileOpen(false)} className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}>
            <Icon size={17} strokeWidth={1.7} /><span>{label}</span>
          </NavLink>)}
        </nav>}
        <main className="mx-auto max-w-[1440px] px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
          <motion.div initial={{ opacity: 0, y: 7 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.28 }}>
            {children}
          </motion.div>
        </main>
      </div>
    </div>
  );
}

function Brand({ compact = false }: { compact?: boolean }) {
  return <Link to="/" className="flex items-center gap-3 px-5 pt-6">
    <span className="grid h-9 w-9 place-items-center rounded-xl border border-cyan/20 bg-cyan/[0.08] text-cyan shadow-glow">
      <Shield size={19} strokeWidth={1.8} />
    </span>
    {!compact && <span><span className="block text-[13px] font-bold tracking-[0.16em] text-white">VAJRA-NET</span><span className="text-[9px] tracking-[0.23em] text-slate-500">INTELLIGENCE PLATFORM</span></span>}
    {compact && <span className="text-[12px] font-bold tracking-[0.13em] text-white">VAJRA-NET AI</span>}
  </Link>;
}

export function PageHeading({ eyebrow, title, description, action }: { eyebrow: string; title: string; description: string; action?: ReactNode }) {
  return <div className="mb-8 flex flex-wrap items-end justify-between gap-5">
    <div><p className="eyebrow mb-2">{eyebrow}</p><h1 className="text-2xl font-semibold tracking-tight text-white sm:text-[30px]">{title}</h1>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-400">{description}</p></div>
    {action}
  </div>;
}

export function Panel({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`glass-panel ${className}`}>{children}</section>;
}

export function StatusBadge({ verdict }: { verdict: Verdict }) {
  const config = verdict === "Supported by Official Evidence"
    ? { icon: ShieldCheck, style: "status-supported" }
    : verdict === "Discrepancy Detected"
      ? { icon: ShieldAlert, style: "status-discrepancy" }
      : { icon: CircleHelp, style: "status-insufficient" };
  const Icon = config.icon;
  return <span className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium ${config.style}`}><Icon size={14} />{verdict}</span>;
}

export function EvidenceCard({ item }: { item: EvidenceItem }) {
  const tone = item.status === "supported" ? "border-mint/15" : item.status === "discrepancy" ? "border-rose-400/20" : "border-amber-300/15";
  return <div className={`rounded-xl border ${tone} bg-white/[0.018] p-4`}>
    <div className="flex flex-wrap items-center justify-between gap-2">
      <span className="text-sm font-medium text-slate-200">{item.label}</span>
      <span className={`text-[10px] font-semibold uppercase tracking-[0.12em] ${item.status === "supported" ? "text-mint" : item.status === "discrepancy" ? "text-rose-300" : "text-amber-200"}`}>{item.status}</span>
    </div>
    <p className="mt-2 break-words text-xs leading-5 text-slate-400">{item.explanation}</p>
    <div className="mt-3 grid gap-2 text-xs sm:grid-cols-2">
      <div className="rounded-lg bg-black/15 p-3"><span className="mb-1 block text-[10px] uppercase tracking-wider text-slate-600">Uploaded document</span><span className="break-words text-slate-300">{item.submitted_values.join(" · ")}</span></div>
      <div className="rounded-lg bg-black/15 p-3"><span className="mb-1 block text-[10px] uppercase tracking-wider text-slate-600">Reference record</span><span className="break-words text-slate-300">{item.reference_values.join(" · ") || "No comparable reference"}</span></div>
    </div>
    {item.citation && <a className="mt-3 inline-flex items-center gap-1.5 text-xs text-cyan hover:text-white" href={item.citation.source_url} target="_blank" rel="noreferrer"><Link2 size={13} />{item.citation.authority} · {item.citation.title}<ArrowRight size={12} /></a>}
    {item.nli_assessment && <p className="mt-2 text-[10px] text-slate-500">
      NLI: {item.nli_assessment.method === "pretrained_nli"
        ? `${item.nli_assessment.label} · raw model score ${item.nli_assessment.confidence?.toFixed(3)} (not calibrated)`
        : item.nli_assessment.method === "inference_error"
          ? `inference failed (${item.nli_assessment.error_type ?? "unknown error"}); result remains insufficient`
          : item.nli_assessment.method === "unavailable"
            ? "model unavailable; no NLI decision"
            : "not run; deterministic field comparison used"}
      {item.retrieval_similarity !== null && item.retrieval_similarity !== undefined && ` · retrieval rank score ${item.retrieval_similarity.toFixed(3)} (not proof)`}
    </p>}
    {item.citation?.snippet && <details className="mt-3 rounded-lg border border-white/[0.06] bg-black/10 p-3">
      <summary className="cursor-pointer text-xs text-slate-300">View cited passage · page {item.citation.page_number ?? "—"}</summary>
      <blockquote className="mt-3 whitespace-pre-wrap border-l border-cyan/30 pl-3 text-xs leading-5 text-slate-400">{item.citation.snippet}</blockquote>
      {item.citation.document_url && item.citation.reference_version_id && <div className="mt-3">
        <p className="mb-2 text-[10px] text-slate-500">Human-reviewed reference PDF · SHA-256 {item.citation.document_sha256}</p>
        <iframe
          title={`Approved source document, page ${item.citation.page_number ?? 1}`}
          src={api.sourceDocumentUrl(item.citation.reference_version_id)}
          loading="lazy"
          referrerPolicy="no-referrer"
          sandbox=""
          className="h-72 w-full rounded-lg border border-white/10 bg-white"
        />
      </div>}
    </details>}
  </div>;
}

export function MetricCard({ label, value, note, icon: Icon, tone = "cyan" }: { label: string; value: string; note: string; icon: typeof FileText; tone?: "cyan" | "mint" }) {
  return <Panel className="p-5">
    <div className="flex items-start justify-between"><div><p className="text-xs text-slate-500">{label}</p><p className="mt-3 text-2xl font-semibold tracking-tight text-white">{value}</p></div>
      <span className={`grid h-9 w-9 place-items-center rounded-lg border ${tone === "mint" ? "border-mint/15 bg-mint/[0.06] text-mint" : "border-cyan/15 bg-cyan/[0.06] text-cyan"}`}><Icon size={17} /></span></div>
    <p className="mt-3 text-[11px] text-slate-500">{note}</p>
  </Panel>;
}

export function EmptyState({ icon: Icon = FileText, title, detail, action }: { icon?: typeof FileText; title: string; detail: string; action?: ReactNode }) {
  return <div className="flex flex-col items-center px-6 py-12 text-center">
    <span className="grid h-12 w-12 place-items-center rounded-2xl border border-white/[0.08] bg-white/[0.025] text-slate-500"><Icon size={21} /></span>
    <h3 className="mt-4 text-sm font-medium text-slate-200">{title}</h3><p className="mt-1 max-w-sm text-xs leading-5 text-slate-500">{detail}</p>
    {action && <div className="mt-5">{action}</div>}
  </div>;
}

export function ButtonLink({ to, children, secondary = false }: { to: string; children: ReactNode; secondary?: boolean }) {
  return <Link to={to} className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-xs font-semibold transition ${secondary ? "border border-white/10 bg-white/[0.03] text-slate-200 hover:bg-white/[0.07]" : "bg-cyan text-[#06131c] hover:bg-[#7ce8f4]"}`}>{children}</Link>;
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return <div className="flex items-center justify-center gap-2 py-12 text-xs text-slate-400"><span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan/20 border-t-cyan" />{label}</div>;
}

export function ErrorMessage({ children }: { children: ReactNode }) {
  return <div role="alert" className="rounded-xl border border-rose-400/20 bg-rose-400/[0.055] px-4 py-3 text-sm text-rose-200">{children}</div>;
}

export function StatusLegend() {
  return <div className="flex flex-wrap gap-3 text-[10px] text-slate-500"><span className="inline-flex items-center gap-1.5"><BadgeCheck size={13} className="text-mint" />Matched evidence</span><span className="inline-flex items-center gap-1.5"><ShieldAlert size={13} className="text-rose-300" />Discrepancy</span><span className="inline-flex items-center gap-1.5"><CircleHelp size={13} className="text-amber-200" />Not covered</span></div>;
}

export function FileName({ children }: { children: ReactNode }) {
  return <span className="inline-flex min-w-0 items-center gap-2 truncate"><FileText size={14} className="shrink-0 text-cyan" />{children}</span>;
}

export function DownloadLink({ href, children, filename }: { href: string; children: ReactNode; filename?: string }) {
  return <a download={filename ?? true} href={href} className="inline-flex items-center gap-2 text-xs text-slate-400 hover:text-cyan"><ArrowDownToLine size={14} />{children}</a>;
}

export { ShieldCheck, Activity };
