# VAJRA-NET AI — Brand Identity Guide

## 1. Brand Concept
**VAJRA-NET AI** is an independent, evidence-led intelligence verification platform designed around **precision, provenance, and explicit uncertainty**. Its geometric *Vajra* prism emblem with neural verification nodes is paired with two distinct visual themes:
- **Modern Editorial SaaS (Light)**: Warm ivory, deep teal navigation, and coral accents.
- **Verdant Intelligence (Dark)**: Forest charcoal, sage green highlights, and burnt amber accents.

The brand intentionally avoids government insignia, military emblems, official seals, or agency branding.

## 2. Logo & Asset Suite
All brand assets live in `frontend/public/brand/` and preserve the exact Vajra-neural geometry:

| Asset | Purpose | Location |
| --- | --- | --- |
| Primary Lockup | Symbol + `VAJRA-NET AI` + `VERDANT INTELLIGENCE` | [vajra-net-logo.svg](file:///C:/VAJRA-NET%20AI/frontend/public/brand/vajra-net-logo.svg) |
| Geometric Symbol | Icon-only mark for sidebar, compact headers, and loading states | [vajra-net-symbol.svg](file:///C:/VAJRA-NET%20AI/frontend/public/brand/vajra-net-symbol.svg) |
| Horizontal Wordmark | Standalone typographic lockup | [vajra-net-wordmark.svg](file:///C:/VAJRA-NET%20AI/frontend/public/brand/vajra-net-wordmark.svg) |
| Browser Favicon | High-contrast 64×64 symbol on `#171F1B` rounded tile | [favicon.svg](file:///C:/VAJRA-NET%20AI/frontend/public/brand/favicon.svg) |

In-app `BrandMark` (`frontend/src/components.tsx`) dynamically adapts its stroke and node colors to the active theme and sidebar surface (`#234E4B` deep teal in Light mode, `#242E25` forest slate in Dark mode).

## 3. Dual-Theme Color System

### Light Theme — Warm Editorial SaaS (`[data-theme="light"]`)
| Token | CSS Variable | Hex | Usage |
| --- | --- | --- | --- |
| Background | `--bg-canvas` | `#F3ECE9` | Warm cream page canvas |
| Header | `--bg-header` | `#FFFAF7` | Soft ivory sticky header |
| Surface | `--bg-surface` | `#FFFAF7` | Soft white cards and panels |
| Sidebar / Nav | `--bg-sidebar` | `#242E25` | Deep forest green navigation rail & mobile drawer |
| Accent | `--accent-sage` | `#9CAF88` | Sage green highlights & pill accents |
| CTA | `--accent-cta` | `#CC5500` | Burnt amber primary action buttons & focus rings |
| Text | `--text-primary` | `#202A29` | Dark charcoal headings & primary copy |
| Muted Text | `--text-muted` | `#596965` | Secondary labels & metadata |

### Dark Theme — Verdant Intelligence (`[data-theme="dark"]`)
| Token | CSS Variable | Hex | Usage |
| --- | --- | --- | --- |
| Background | `--bg-canvas` | `#171F1B` | Deep forest charcoal canvas |
| Sidebar / Nav | `--bg-sidebar` | `#242E25` | Forest slate navigation rail |
| Surface | `--bg-surface` | `#303D32` | Sage-charcoal cards with subtle gradient |
| Primary | `--accent-primary` | `#9CAF88` | Sage green highlights & success states |
| Secondary / CTA | `--accent-cta` | `#CC5500` | Burnt amber action buttons & focus rings |
| Neutral / Muted | `--text-muted` | `#A7A7A7` | Secondary labels & metadata |
| Text | `--text-primary` | `#F5F0E8` | Warm alabaster headings & body copy |

## 4. Typography
- **UI Sans**: `Inter`, `ui-sans-serif`, `system-ui`, `sans-serif`
- **Technical / Eyebrow Mono**: `DM Mono`, `ui-monospace`, `SFMono-Regular`, `monospace` (`0.18em` tracking)
- **Tabular Numerals**: `.tabular-nums` on animated KPI counters.
