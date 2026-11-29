# Ofnir — UI Design Brief (Stage 1 Deliverable)

**Status:** Locked Stage 1 Deliverable (refined with `ui-ux-pro-max` & Tailwind v4 / Recharts v3 verification, 2026-11-29)

## 1. Primary User & Context

An independent, serious equity investor conducting deep-dive fundamental research at a desktop workstation (primary viewport: `1280px–1600px`) who also reviews saved dossiers and thesis alerts on tablet (`768px–1024px`) and mobile (`390px`).

The user does **not** want a gamified retail trading app, neon crypto-terminal clichés, or a scrolling generic chat window. They want the calm, high-signal clarity of a modern institutional research desk paired with precision data visualization.

## 2. Page Purpose & Visual Direction

- **Product Tone:** Editorial-grade financial precision—calm, skeptical, analytical, and transparent. High information density without visual clutter; every visual element earns its pixel budget by surfacing evidence, risk, or valuation sensitivity.
- **Visual Direction ("Nordic Editorial Quant Desk"):**
  - **Surfaces:** Crisp neutral light mode as default (`#F8F9FA` canvas, `#FFFFFF` elevated cards, subtle `1px` hairline borders `#E2E8F0`) with a first-class deep slate dark mode (`#0B0F14` canvas, `#111827` surface, `#1F2937` hairlines)—never pure pitch-black glare or flashy gradients.
  - **Typography:** Clean geometric/neo-grotesque sans-serif for UI chrome and headings (e.g., `Inter` or `Plus Jakarta Sans`), paired with a crisp editorial serif optional accent only for report titles if desired, and strict **`font-variant-numeric: tabular-nums`** monospace/tabular numerals (e.g., `JetBrains Mono` or `IBM Plex Mono`) for every price, multiple, percentage, and financial table cell so decimals align vertically.
  - **Semantic Color System:** Muted, accessible institutional accents—restrained ink/slate primary, disciplined semantic tokens only for meaning:
    - **Bull / Positive / Verified:** Deep emerald (`#059669` light / `#34D399` dark)
    - **Bear / Negative / Veto:** Crimson rose (`#DC2626` light / `#F87171` dark)
    - **Caution / Unverified Claim / Placeholder Data:** Warm amber (`#D97706` light / `#FBBF24` dark)
    - **Neutral / Benchmark / Cash:** Cool slate
  - **Motion:** Functional and understated via **Motion**—quick opacity/height transitions (`150ms–220ms`), smooth drawer reveals, and subtle pipeline progress indicators; strictly respect `prefers-reduced-motion`. Avoid decorative particle/confetti noise.

## 3. Core User Flows (MVP Vertical Slice)

1. **Command & Ingestion Flow (`Cmd+K` or Watchlist Bar):**
   - User types a U.S. ticker (e.g., `MSFT`) into a `cmdk` command palette or quick-analyze bar.
   - Real-time staged progress stepper shows each pipeline stage (Data Cache -> Deterministic Quant -> Specialists -> Bull/Bear Debate -> Verification -> Risk Gate) with elapsed time and cache-hit badges.
2. **Dossier Triage Flow (Overview -> Risk -> Valuation):**
   - User lands on the **Equity Dossier** view.
   - Immediately sees the **Company Identity Header** (price, market cap, cache timestamp, data-source badge), **Hard Risk Gate Banner** (`CLEAR`, `CAUTION`, or prominent non-dismissible `VETO`), and a compact KPI strip (ROIC, FCF Yield, Net Debt/EBITDA, Reverse-DCF Implied Growth).
3. **Interactive Reverse-DCF & Scenario Exploration:**
   - User adjusts deterministic assumptions (discount rate, terminal multiple, growth rate) or toggles `12m / 3y / 5y` horizons and watches Recharts scenario distributions and sensitivity heatmaps recalculate instantaneously without re-running LLMs.
4. **Adversarial Bull vs. Bear & Citation Drill-Down:**
   - User reads side-by-side **Bull Case** vs. **Bear Case** cards (stacking cleanly on mobile), each claim tagged with a Verification badge (`Verified Math`, `Filing Cited`, or `Unverified`) and clickable citation pills (`[10-K FY25 §7]`).
   - Clicking any citation opens a right-hand **Evidence Drawer** showing the exact cached filing excerpt, record ID, source vendor, and `as_of_date` timestamp.
5. **Thesis Checkpoint Logging Flow:**
   - User clicks **Save Thesis Checkpoint**, records stance (`Buy`, `Watch`, `Pass / Cash`, `Avoid`), enters 3–5 quarterly operational KPIs and catalyst probabilities (`0–100%`), and commits the immutable snapshot—receiving confirmation via Sonner toast and seeing it appear in the Thesis History tab.

## 4. Page Hierarchy & Layout Architecture

- **Persistent Shell:** Slim left rail (collapsible on tablet, bottom/drawer nav on mobile) with Watchlist tickers, Quick Analyze (`Cmd+K` trigger), and Theme Toggle.
- **Dossier Workspace (2-zone responsive layout):**
  - **Top Sticky Summary Band:** Ticker, Company Name, Last Cached Price, `as_of_date` freshness indicator, Hard Risk Gate status pill, and primary `Run Refresh` / `Save Thesis` actions.
  - **Main Structured Tabs (Radix Tabs):**
    1. `Executive Synthesis` — Hard Risk Gate details, Probability-Weighted Scenario Chart (Recharts), Key Metrics Table, and Top Bull/Bear Catalysts.
    2. `Valuation & Quant` — Interactive Reverse-DCF controls, 5-year historical financial trends (Recharts), ROIC/Cash Conversion breakdown, and Sensitivity Matrix.
    3. `Bull vs. Bear & Forensics` — Adversarial 2-column argument comparison, Forensic Red-Flag checklist, and Specialist findings with inline citation pills.
    4. `Thesis & Audit Log` — Saved thesis checkpoints, quarterly KPI tracker, and catalyst probability log.
  - **Contextual Slide-Over Drawer (Radix Sheet/Dialog):** Source Citation Inspector & Raw Provenance Metadata (`cache_record_id`, `source`, `retrieved_at`, `as_of_date`).

## 5. Component & Library Strategy

Install only what the active vertical slice requires:

- **Framework & Styling:** Vite + React 19 + TypeScript (`pnpm 10`) with **Tailwind CSS v4** (`@tailwindcss/vite`, CSS-first `@theme` semantic tokens, `class`-toggled dark mode persisted in `localStorage` with system fallback, explicit `.tabular-nums` financial typography utility, and `min-h-dvh` mobile-safe layout).
- **Primitives & Core Controls:** `shadcn/ui` + Radix UI (`Tabs`, `Sheet`, `Dialog`, `Tooltip`, `Badge`, `Table`, `Slider`, `Switch`, `Skeleton`) + `lucide-react` SVG icons only (never emoji icons; consistent stroke width).
- **Command & Feedback:** `cmdk >= 1.1.0` for instant ticker lookup/switching (`Cmd+K` / `Ctrl+K`); `sonner >= 2.0.0` for non-blocking ingestion/save notifications (`aria-live="polite"`); Radix tooltips for metric definitions.
- **Data Visualization:** **Recharts v3** styled strictly with semantic CSS tokens (avoiding legacy Recharts v2 `chart.tsx` prop types), pairing color with direct labels, markers, or accessible tabular fallbacks so Bull/Bear/Base and Veto states never rely on color alone.
- **Motion & Polish:** `motion >= 12.0.0` for subtle 150–220ms `opacity`/`transform` transitions honoring `prefers-reduced-motion`; never animate layout width/height or block input.
- **Deferred until needed:** `dnd-kit`, `Embla Carousel`, and `Magic UI` remain deferred per the Simplicity Gate until a milestone explicitly requires them.
- **Verification Tooling:** Storybook (`@storybook/react-vite`) focused on high-risk state components (`RiskGateBanner`, `KpiStrip`, `EvidenceDrawer`), `@axe-core/playwright` (automated WCAG 2.2 AA audit), and Playwright across desktop (`1440x900`), tablet (`768x1024`), and mobile (`390x844`) viewports in both light and dark modes.

## 6. UI Acceptance Criteria

1. **Zero horizontal overflow or text clipping** across `390px`, `768px`, and `1440px` viewports verified via Playwright screenshots.
2. **Tabular numerical alignment** enforced across all financial tables, valuation cards, and scenario charts.
3. **Complete state coverage:** Every asynchronous view handles `empty` (first launch / no ticker selected), `loading` (staged pipeline progress + layout-matched skeletons), `error` (graceful API rate-limit or network failure banner with retry), and `success` (populated dossier) states cleanly.
4. **Unmissable Risk Veto hierarchy:** When a hard risk gate trips, the `VETO` state is visually dominant above the fold in both light and dark modes without relying on color alone (uses icon + uppercase label + structured reason list).
5. **Accessible keyboard, touch & screen-reader compliance:** Full keyboard navigation (`Cmd+K`/`Ctrl+K`, skip-to-content link, visible focus rings, Tab/Escape traversal through tabs/drawers/tooltips), `>= 44x44px` interactive touch targets on mobile/tablet, WCAG AA contrast (`>= 4.5:1` text, `>= 3:1` chart marks) in both light and dark modes, `prefers-reduced-motion` support, and **zero critical or serious `axe-core` violations**.
6. **Clean runtime verification:** Zero uncaught browser console errors and zero unexpected failed network requests during full end-to-end Playwright walkthroughs.
