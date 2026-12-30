import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  Activity, Bell, ChevronLeft, ChevronRight, CircleHelp, FileCheck2, FileText,
  Home, LayoutDashboard, Menu, Moon, Settings, ShieldAlert, ShieldCheck, Sun, User, X,
} from "lucide-react";
import { Link, NavLink, useLocation } from "react-router-dom";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { useEffect, useState } from "react";
import type { Verdict } from "../types";

export type DefenceTheme = "dark" | "light";

export function useDefenceTheme(): [DefenceTheme, () => void] {
  const [theme, setTheme] = useState<DefenceTheme>(() => {
    if (typeof window === "undefined") return "dark";
    const attr = document.documentElement.getAttribute("data-theme");
    if (attr === "light" || attr === "dark") return attr;
    const saved = window.localStorage.getItem("vajra-theme");
    if (saved === "light" || saved === "dark") return saved;
    return window.matchMedia?.("(prefers-color-scheme: light)").matches ? "light" : "dark";
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    window.localStorage.setItem("vajra-theme", theme);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", theme === "light" ? "#F4F3EC" : "#07131D");
  }, [theme]);

  const toggle = () => setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  return [theme, toggle];
}

export function BrandMark({ size = 24 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" fill="none" aria-hidden="true" className="shrink-0">
      <path d="M32 4L52 12L58 32L52 52L32 60L12 52L6 32L12 12L32 4Z" stroke="var(--accent-primary)" strokeWidth="2.1" strokeOpacity="0.55" />
      <path d="M32 10L39 21L32 25L25 21L32 10Z" stroke="var(--accent-primary)" strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M32 54L39 43L32 39L25 43L32 54Z" stroke="var(--radar-green)" strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M13 32L23 25L27 32L23 39L13 32Z" stroke="var(--accent-primary)" strokeWidth="2" strokeLinejoin="round" />
      <path d="M51 32L41 25L37 32L41 39L51 32Z" stroke="var(--radar-green)" strokeWidth="2" strokeLinejoin="round" />
      <path d="M32 24L40 32L32 40L24 32L32 24Z" fill="var(--accent-primary)" fillOpacity="0.18" stroke="var(--accent-primary)" strokeWidth="2.2" strokeLinejoin="round" />
      <circle cx="32" cy="32" r="2.8" fill="var(--accent-primary)" />
    </svg>
  );
}

export function ThemeToggle({ theme, onToggle }: { theme?: DefenceTheme; onToggle?: () => void }) {
  const [internalTheme, internalToggle] = useDefenceTheme();
  const activeTheme = theme ?? internalTheme;
  const handleToggle = onToggle ?? internalToggle;

  return (
    <button
      type="button"
      onClick={handleToggle}
      aria-label={activeTheme === "dark" ? "Switch to Light Defence theme" : "Switch to Dark Defence theme"}
      title={activeTheme === "dark" ? "Light Defence theme" : "Dark Defence theme"}
      className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-line bg-panel px-2.5 text-xs font-medium text-[var(--text-primary)] hover:border-line-active"
    >
      {activeTheme === "dark" ? <Sun size={14} className="text-[var(--status-warning)]" /> : <Moon size={14} className="text-[var(--accent-primary)]" />}
      <span className="hidden font-mono text-[10px] uppercase tracking-wider sm:inline">
        {activeTheme === "dark" ? "Light" : "Dark"}
      </span>
    </button>
  );
}

interface TacticalButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost";
  children: ReactNode;
}

export function TacticalButton({ variant = "primary", className = "", children, ...rest }: TacticalButtonProps) {
  const styles =
    variant === "primary"
      ? "bg-cta text-[var(--accent-cta-text)] hover:opacity-90"
      : variant === "secondary"
        ? "border border-line bg-panel text-[var(--text-primary)] hover:border-line-active"
        : "border border-transparent text-[var(--text-muted)] hover:border-line hover:text-[var(--text-primary)]";
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-45 ${styles} ${className}`}
      {...rest}
    >
      {children}
    </button>
  );
}

export function TacticalCard({ children, className = "", interactive = false }: { children: ReactNode; className?: string; interactive?: boolean }) {
  return (
    <section className={`tactical-panel ${interactive ? "tactical-panel-interactive" : ""} ${className}`}>
      {children}
    </section>
  );
}

export function IntelligenceCard({
  eyebrow,
  title,
  value,
  meta,
  icon: Icon,
}: {
  eyebrow: string;
  title?: string;
  value: string;
  meta: string;
  icon: typeof FileText;
}) {
  return (
    <TacticalCard interactive className="flex h-full flex-col justify-between p-4 sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="eyebrow">{eyebrow}</p>
          {title && <p className="mt-1 text-xs font-medium text-[var(--text-muted)]">{title}</p>}
          <p className="mt-2 text-2xl font-semibold tracking-tight text-[var(--text-primary)] tabular-nums sm:text-[28px]">
            {value}
          </p>
        </div>
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-line bg-elevated text-[var(--accent-primary)]">
          <Icon size={17} />
        </span>
      </div>
      <p className="mt-3 border-t border-line pt-2.5 text-[11px] text-[var(--text-muted)]">{meta}</p>
    </TacticalCard>
  );
}

export function EvidenceStatusBadge({ verdict }: { verdict: Verdict }) {
  const config =
    verdict === "Supported by Official Evidence"
      ? { icon: ShieldCheck, style: "status-supported" }
      : verdict === "Discrepancy Detected"
        ? { icon: ShieldAlert, style: "status-discrepancy" }
        : { icon: CircleHelp, style: "status-insufficient" };
  const Icon = config.icon;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-semibold ${config.style}`}>
      <Icon size={14} />
      {verdict}
    </span>
  );
}

export function TacticalAlert({
  tone = "warning",
  title,
  description,
  icon: Icon = ShieldAlert,
}: {
  tone?: "warning" | "danger" | "success";
  title: string;
  description: string;
  icon?: typeof ShieldAlert;
}) {
  const style =
    tone === "danger"
      ? "border-danger/40 bg-danger/10 text-danger"
      : tone === "success"
        ? "status-supported"
        : "status-insufficient";
  return (
    <div className={`rounded-lg border p-3.5 ${style}`}>
      <div className="flex items-center gap-2 text-xs font-semibold">
        <Icon size={15} className="shrink-0" />
        <span>{title}</span>
      </div>
      <p className="mt-1.5 text-xs leading-5 text-[var(--text-muted)]">{description}</p>
    </div>
  );
}

export function VerificationStep({
  number,
  title,
  description,
  active = false,
}: {
  number: string;
  title: string;
  description: string;
  active?: boolean;
}) {
  return (
    <div className="flex items-start gap-3.5 rounded-lg border border-line bg-[var(--bg-inset)] p-3.5 transition hover:border-line-active">
      <div
        className={`grid h-8 w-8 shrink-0 place-items-center rounded-md border font-mono text-[11px] font-semibold ${
          active
            ? "border-[var(--border-active)] bg-[var(--accent-primary)]/15 text-[var(--accent-primary)]"
            : "border-line bg-panel text-[var(--radar-green)]"
        }`}
      >
        {number}
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold text-[var(--text-primary)]">{title}</p>
        <p className="mt-0.5 text-xs leading-5 text-[var(--text-muted)]">{description}</p>
      </div>
    </div>
  );
}

export function VerificationProtocol() {
  return (
    <section className="protocol-panel relative overflow-hidden p-5 sm:p-6">
      <div className="flex items-center justify-between border-b border-line pb-4">
        <div>
          <p className="eyebrow">VERIFICATION PROTOCOL</p>
          <p className="mt-1 text-sm font-semibold text-[var(--text-primary)]">
            Deterministic &amp; NLI evidence trace
          </p>
        </div>
        <span className="grid h-9 w-9 place-items-center rounded-lg border border-line bg-[var(--bg-inset)] text-[var(--accent-primary)]">
          <ShieldCheck size={18} />
        </span>
      </div>

      <div className="space-y-3 py-5">
        <VerificationStep
          number="01"
          title="Extract"
          description="Parse recruitment PDFs, URL structures, or sentence-level claims."
          active
        />
        <VerificationStep
          number="02"
          title="Compare"
          description="Retrieve only curator-approved sources with SHA-256 provenance."
        />
        <VerificationStep
          number="03"
          title="Explain"
          description="Return exact citations, discrepancies, or Insufficient Evidence."
        />
      </div>

      <TacticalAlert
        tone="warning"
        title="Uncertainty is a valid outcome"
        description="When approved evidence is absent or incomplete, VAJRA-NET AI reports Insufficient Evidence instead of guessing."
      />
    </section>
  );
}

export function RadarGridOverlay() {
  return (
    <div
      aria-hidden="true"
      className="radar-grid-overlay pointer-events-none absolute inset-0 z-0 overflow-hidden"
    >
      <div className="absolute left-4 top-4 h-4 w-4 border-l border-t border-line opacity-60" />
      <div className="absolute right-4 top-4 h-4 w-4 border-r border-t border-line opacity-60" />
    </div>
  );
}

export function DefenceLandscape({ theme }: { theme: DefenceTheme }) {
  const src = theme === "light" ? "/brand/light-defence-landscape.webp" : "/brand/dark-defence-landscape.webp";
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 bottom-0 z-0 h-[340px] overflow-hidden sm:h-[400px] lg:h-[440px]">
      <img
        src={src}
        alt=""
        className={`h-full w-full object-cover object-bottom ${theme === "light" ? "opacity-55" : "opacity-75"}`}
      />
      <div
        className="absolute inset-0"
        style={{
          background:
            "linear-gradient(to bottom, var(--bg-canvas) 0%, transparent 45%, transparent 88%, var(--bg-canvas) 100%)",
        }}
      />
    </div>
  );
}

export const defenceNavItems = [
  { to: "/", label: "Home", icon: Home },
  { to: "/recruitment", label: "Verify", icon: FileCheck2 },
  { to: "/news", label: "Intelligence", icon: ShieldAlert },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/dashboard", label: "Workspace", icon: LayoutDashboard },
  { to: "/analytics", label: "Agents", icon: Activity },
  { to: "/news-review", label: "Settings", icon: Settings },
];

export function DefenceHeader({
  theme,
  onToggleTheme,
  mobileOpen,
  onToggleMobile,
  showMobileMenuButton = true,
}: {
  theme: DefenceTheme;
  onToggleTheme: () => void;
  mobileOpen?: boolean;
  onToggleMobile?: () => void;
  showMobileMenuButton?: boolean;
}) {
  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-line bg-[var(--bg-header)] px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <div className="flex items-center gap-3">
        {showMobileMenuButton && onToggleMobile && (
          <button
            type="button"
            onClick={onToggleMobile}
            aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={mobileOpen}
            className="grid h-8 w-8 place-items-center rounded-lg border border-line bg-panel text-[var(--text-primary)] lg:hidden"
          >
            {mobileOpen ? <X size={16} /> : <Menu size={16} />}
          </button>
        )}
        <Link to="/" className="flex items-center gap-2.5">
          <span className="grid h-8 w-8 place-items-center rounded-lg border border-line bg-panel">
            <BrandMark size={20} />
          </span>
          <span className="text-xs font-bold tracking-[0.14em] text-[var(--text-primary)] sm:text-sm">
            VAJRA-NET <span className="text-[var(--accent-primary)]">AI</span>
          </span>
        </Link>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        <Link
          to="/about"
          className="hidden text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)] md:inline"
        >
          Platform Policy
        </Link>
        <span className="hidden h-4 w-px bg-[var(--border-subtle)] md:inline-block" aria-hidden="true" />
        <ThemeToggle theme={theme} onToggle={onToggleTheme} />
        <Link
          to="/dashboard"
          className="hidden items-center gap-1.5 rounded-lg bg-cta px-3 py-1.5 text-xs font-semibold text-[var(--accent-cta-text)] hover:opacity-90 sm:inline-flex"
        >
          Open Workspace
        </Link>
        <Link
          to="/news-review"
          aria-label="Curator notifications and review queue"
          title="Curator review queue"
          className="grid h-8 w-8 place-items-center rounded-lg border border-line bg-panel text-[var(--text-muted)] hover:border-line-active hover:text-[var(--text-primary)]"
        >
          <Bell size={14} />
        </Link>
        <Link
          to="/references"
          aria-label="Curator profile and reference governance"
          title="Curator Governance"
          className="grid h-8 w-8 place-items-center rounded-lg border border-line bg-panel text-[var(--accent-primary)] hover:border-line-active"
        >
          <User size={14} />
        </Link>
      </div>
    </header>
  );
}

export function DefenceSidebar({
  mobileOpen,
  onCloseMobile,
}: {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const location = useLocation();
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    onCloseMobile();
  }, [location.pathname]);

  return (
    <>
      <aside
        aria-label="Command navigation"
        className={`fixed inset-y-0 left-0 top-16 z-20 hidden flex-col border-r border-line bg-[var(--bg-sidebar)] transition-[width] duration-200 lg:flex ${
          expanded ? "w-[224px]" : "w-[78px]"
        }`}
      >
        <div className="flex items-center justify-end border-b border-line px-3 py-2.5">
          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            aria-label={expanded ? "Collapse navigation sidebar" : "Expand navigation sidebar"}
            className="grid h-7 w-7 place-items-center rounded-md border border-line bg-panel text-[var(--sidebar-muted)] hover:text-[var(--sidebar-text)]"
          >
            {expanded ? <ChevronLeft size={14} /> : <ChevronRight size={14} />}
          </button>
        </div>

        <nav className="flex-1 space-y-1.5 overflow-y-auto px-2.5 py-4" aria-label="Primary sections">
          {defenceNavItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              title={expanded ? undefined : label}
              className={({ isActive }) =>
                `nav-link ${expanded ? "" : "justify-center px-0"} ${isActive ? "nav-link-active" : ""}`
              }
            >
              <Icon size={17} strokeWidth={1.8} className="shrink-0" />
              {expanded && <span className="truncate">{label}</span>}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-line p-3">
          <div className={`rounded-lg border border-line bg-panel p-2 text-center font-mono text-[9px] text-[var(--sidebar-muted)]`}>
            {expanded ? "OPS · EVIDENCE-FIRST" : "OPS"}
          </div>
        </div>
      </aside>

      <AnimatePresence>
        {mobileOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.15 }}
              onClick={onCloseMobile}
              className="fixed inset-0 top-16 z-20 bg-black/50 lg:hidden"
              aria-hidden="true"
            />
            <motion.nav
              aria-label="Mobile command navigation"
              initial={prefersReducedMotion ? { opacity: 1 } : { opacity: 0, x: -12 }}
              animate={{ opacity: 1, x: 0 }}
              exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, x: -12 }}
              transition={{ duration: 0.18 }}
              className="fixed inset-y-0 left-0 top-16 z-30 w-64 overflow-y-auto border-r border-line bg-[var(--bg-sidebar)] p-4 shadow-elevated lg:hidden"
            >
              <p className="eyebrow mb-3 px-2">COMMAND NAVIGATION</p>
              <div className="space-y-1">
                {defenceNavItems.map(({ to, label, icon: Icon }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={to === "/"}
                    onClick={onCloseMobile}
                    className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}
                  >
                    <Icon size={17} strokeWidth={1.8} />
                    <span>{label}</span>
                  </NavLink>
                ))}
              </div>
              <div className="mt-5 border-t border-line pt-4 space-y-1">
                <NavLink to="/website-risk" onClick={onCloseMobile} className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}>
                  <span>Website Risk</span>
                </NavLink>
                <NavLink to="/references" onClick={onCloseMobile} className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}>
                  <span>Reference Review</span>
                </NavLink>
                <NavLink to="/about" onClick={onCloseMobile} className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}>
                  <span>Platform Policy</span>
                </NavLink>
              </div>
            </motion.nav>
          </>
        )}
      </AnimatePresence>
    </>
  );
}
