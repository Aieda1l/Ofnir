# Ofnir - Gap Analysis (Current State vs. MVP & Phases A-E)

**Last Updated:** 2026-12-04 (Phases A-E Complete & Verified)

Evidence-backed comparison of the implemented repository state against all 8 acceptance criteria in `docs/MVP_SCOPE.md` and the evolved Phases A-E roadmap (`docs/ROADMAP.md`).

| # | Acceptance Criterion | Current State | Verification Evidence | Phase |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Zero-Cost End-to-End Ingestion & TTL Cache** | **Complete** | Atomic SQLite WAL+FTS5 transactions, versioned migrations, multi-form SEC EDGAR + XBRL YTD/Q4 reconstruction, corporate-action-aware Tiingo sync, Finnhub news/quote, multi-year FRED/ALFRED macro (`test_storage.py`, `test_providers.py`, `test_phase_a_integrity.py`). | Phase A |
| 2 | **Provider Swappability Proof** | **Complete** | Strict `Protocol` boundaries in `providers/protocols.py` and `llm/client.py`; AST/import boundary assertions verify zero vendor SDK or raw HTTP leakage into `quant/`, `risk/`, `discovery/`, `portfolio/`, `thesis/`, `validation/`, or `api/` (`test_providers.py`, `test_agents.py`). | Phases A & D |
| 3 | **Deterministic Math Integrity** | **Complete** | Pure-Python fundamentals/forensics (ROIC, Piotroski F, Beneish M, Altman Z, accruals, momentum), sector-aware valuation + Reverse-DCF bisection solver + 5x5 sensitivity grid + Monte Carlo + broad-universe discovery (`test_quant.py`, `test_discovery.py`). | Phase B |
| 4 | **Hard Risk Veto Enforcement** | **Complete** | Context-aware non-overridable `CLEAR` / `CAUTION` / `VETO` / `INSUFFICIENT_DATA` gate across operating, bank, REIT, and high-growth models + FTS5 going-concern scan + dominant above-the-fold UI `RiskGateBanner` (`test_risk_gate.py`, `workstation.spec.ts`). | Phases B & E |
| 5 | **Grounded & Verified AI Output** | **Complete** | Provider-agnostic `LLMRouter` + offline deterministic client, prompt-injection sanitizer, 3 specialists, blind independent Bull/Bear debate, structured claim taxonomy, and deterministic numerical/citation verifier (`test_agents.py`). | Phase D |
| 6 | **Permanent Thesis Persistence & Monitoring** | **Complete** | Append-only versioned `thesis_checkpoints` SQLite ledger, material-event health evaluation, immutable REST endpoints, and Thesis & Audit Log UI composer (`test_thesis.py`, `test_api.py`, `workstation.spec.ts`). | Phases C & E |
| 7 | **Portfolio Intelligence & Validation Lab** | **Complete** | Holdings concentration/correlation/shrinkage risk, Buy/Hold/Watch/Reduce/Exit guidance, walk-forward 6-strategy benchmark comparison with survivorship disclosures, paper portfolio accounting, and Brier calibration (`test_portfolio.py`, `test_validation_lab.py`). | Phase C |
| 8 | **UI Quality, Offline Mode & Verification Gates** | **Complete** | All 7 UI workflow stages executed on 8-ticker `OFNIR_OFFLINE_FIXTURE_MODE=true` fixtures: `tsc`, `eslint`, `vitest` (5/5), chunk-split Vite `build`, `build-storybook`, Playwright responsive `390x844`/`768x1024`/`1440x900` light/dark, Stage 6 visual critique-and-fix, and 0 serious/critical `axe-core` WCAG 2.2 AA violations. | Phase E |

## Remaining Operational Boundaries (Intentional / Non-Blocking)

- **Live API Keys:** Automated tests run offline against deterministic fixtures; live data retrieval requires user-supplied `.env` values (`OFNIR_SEC_USER_AGENT`, `TIINGO_API_KEY`, `FINNHUB_API_KEY`, `FRED_API_KEY`, and optional LLM keys or `OFNIR_LOCAL_LLM_BASE_URL`).
- **Provisional Discovery Weights:** Medium-term and long-term QVM factor weights remain labeled provisional until prospective paper-portfolio outcomes accumulate.
- **Free EOD Survivorship Boundary:** Free equity price providers exclude delisted tickers; historical walk-forward views display explicit survivorship-bias disclosures.
