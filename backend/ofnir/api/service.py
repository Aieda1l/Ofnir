"""Workstation orchestration service wiring storage, providers, quant, risk, portfolio, and AI."""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from ofnir.agents import QualitativeResearchReport, run_qualitative_research
from ofnir.api.schemas import (
    CalibrationOverviewResponse,
    CatalystOutcomeCreateRequest,
    DiscoveryRequest,
    DossierPayload,
    EvidenceChunkSnippet,
    EvidenceResponse,
    HealthResponse,
    PortfolioEvaluateRequest,
    PortfolioHoldingUpsertRequest,
    PortfolioResponse,
    RecalculateResponse,
    ThesisCreateRequest,
    ThesisListResponse,
    ValidationRunRequest,
    ValidationRunResponse,
    WatchlistItem,
)
from ofnir.config import Settings
from ofnir.discovery import (
    DiscoveryRunResult,
    UniverseCandidateInput,
    run_opportunity_discovery,
)
from ofnir.llm import build_llm_router
from ofnir.portfolio import CandidateResearchContext, evaluate_portfolio
from ofnir.providers.fixtures import SUPPORTED_FIXTURE_TICKERS
from ofnir.providers.protocols import IngestionBundle, NewsItem, ProviderFreshness, QuoteSnapshot
from ofnir.providers.service import DataIngestionService
from ofnir.quant import (
    QuantMetricsReport,
    ValuationAssumptions,
    ValuationReport,
    compute_quant_metrics,
    compute_valuation,
)
from ofnir.risk import RiskGateResult, evaluate_hard_risk_gate
from ofnir.storage.db import SCHEMA_VERSION, get_connection, init_db
from ofnir.storage.models import (
    CatalystOutcomeRecord,
    DossierRunRecord,
    FilingMetadata,
    MacroObservation,
    PortfolioHolding,
    PriceBar,
    SecurityMasterRecord,
    ThesisCheckpoint,
    ThesisCheckpointCreate,
)
from ofnir.storage.repository import StorageRepository
from ofnir.thesis import (
    build_thesis_checkpoint_payload,
    compute_brier_calibration,
    evaluate_thesis_health,
)
from ofnir.validation import (
    HistoricalSecurityData,
    build_experiment_records,
    run_walk_forward_validation,
)

_TICKER_RE = re.compile(r"^[A-Z0-9.\-]{1,12}$")


def normalize_symbol(symbol: str) -> str:
    cleaned = symbol.strip().upper()
    if not cleaned or not _TICKER_RE.match(cleaned):
        raise ValueError(f"Invalid ticker symbol: {symbol!r}")
    return cleaned


class OfnirWorkstationService:
    """Stateful local-first orchestrator used by the FastAPI routes."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        conn = init_db(settings.ofnir_db_path)
        conn.close()
        self.repo = StorageRepository(settings.ofnir_db_path)
        self._ingestion: DataIngestionService | None = None
        self.llm_router = build_llm_router(settings)

    @property
    def ingestion(self) -> DataIngestionService:
        if self._ingestion is None:
            self._ingestion = DataIngestionService(self.repo, self.settings)
        return self._ingestion

    def get_health(self) -> HealthResponse:
        conn = get_connection(self.settings.ofnir_db_path)
        try:
            mode_row = conn.execute("PRAGMA journal_mode;").fetchone()
            wal_mode = bool(mode_row and str(mode_row[0]).lower() == "wal")
        finally:
            conn.close()
        runs = self.repo.list_watchlist_runs()
        return HealthResponse(
            status="ok",
            db_path=str(self.settings.ofnir_db_path),
            wal_mode=wal_mode,
            schema_version=SCHEMA_VERSION,
            offline_fixture_mode=self.settings.ofnir_offline_fixture_mode,
            providers_configured={
                "sec_edgar": bool(self.settings.ofnir_sec_user_agent),
                "tiingo": bool(self.settings.tiingo_api_key),
                "finnhub": bool(self.settings.finnhub_api_key),
                "fred": bool(self.settings.fred_api_key),
                "anthropic": bool(self.settings.anthropic_api_key),
                "openai": bool(self.settings.openai_api_key),
                "gemini": bool(self.settings.gemini_api_key),
                "chatgpt2api": bool(self.settings.chatgpt2api_base_url),
                "local_llm": bool(self.settings.ofnir_local_llm_base_url),
            },
            primary_llm=(
                f"{self.llm_router.primary_client.provider_name}:"
                f"{self.llm_router.primary_client.model}"
            ),
            secondary_llm=(
                f"{self.llm_router.secondary_client.provider_name}:"
                f"{self.llm_router.secondary_client.model}"
            ),
            watchlist_count=len(runs),
            available_fixture_tickers=sorted(SUPPORTED_FIXTURE_TICKERS),
        )

    def list_watchlist(self) -> list[WatchlistItem]:
        runs_by_ticker = {r.ticker.upper(): r for r in self.repo.list_watchlist_runs()}
        masters = {m.ticker.upper(): m for m in self.repo.list_security_master()}
        tickers: set[str] = set(runs_by_ticker.keys()) | set(masters.keys())
        if self.settings.ofnir_offline_fixture_mode:
            tickers |= set(SUPPORTED_FIXTURE_TICKERS)

        items: list[WatchlistItem] = []
        for ticker in sorted(tickers):
            run = runs_by_ticker.get(ticker)
            sm = masters.get(ticker)
            if run is not None:
                q_json = run.quant_json or {}
                quant_data = q_json.get("quant", q_json)
                val_data = q_json.get("valuation", {})
                r_json = run.risk_json or {}
                items.append(
                    WatchlistItem(
                        ticker=ticker,
                        company_name=str(
                            q_json.get("company_name") or (sm.company_name if sm else ticker)
                        ),
                        sector=sm.sector if sm else str(q_json.get("sector", "Unclassified")),
                        business_model=(
                            sm.business_model
                            if sm
                            else quant_data.get("business_model", "operating")
                        ),
                        latest_price=quant_data.get("current_price"),
                        fair_value_base=val_data.get("fair_value_base"),
                        margin_of_safety_base=val_data.get("margin_of_safety_base"),
                        as_of_date=quant_data.get("as_of_date")
                        or quant_data.get("latest_period_end"),
                        risk_gate_status=str(r_json.get("status", "INSUFFICIENT_DATA")),
                        business_quality_tier=str(
                            val_data.get("business_quality_tier", "insufficient_data")
                        ),
                        valuation_tier=str(val_data.get("valuation_tier", "insufficient_data")),
                        last_analyzed_at=run.created_at,
                        has_dossier=True,
                        is_placeholder_fixture=run.is_placeholder_fixture,
                    )
                )
            else:
                items.append(
                    WatchlistItem(
                        ticker=ticker,
                        company_name=sm.company_name if sm else ticker,
                        sector=sm.sector if sm else "Unclassified",
                        business_model=sm.business_model if sm else "operating",
                        has_dossier=False,
                        is_placeholder_fixture=self.settings.ofnir_offline_fixture_mode,
                    )
                )
        return items

    def _primary_cache_ids(self, bundle: IngestionBundle) -> dict[str, str]:
        ids: dict[str, str] = {}
        for fresh in bundle.freshness:
            if fresh.cache_record_id and fresh.record_type not in ids:
                ids[fresh.record_type] = fresh.cache_record_id
        if "fundamentals" not in ids and bundle.financial_facts:
            ids["fundamentals"] = bundle.financial_facts[0].cache_record_id
        if "filings" not in ids and bundle.filing_chunks:
            ids["filings"] = bundle.filing_chunks[0].cache_record_id
        if "prices" not in ids and bundle.price_bars:
            ids["prices"] = bundle.price_bars[0].cache_record_id
        return ids

    def analyze_ticker(
        self,
        symbol: str,
        *,  # keyword-only
        force_refresh: bool = False,
        as_of_date: str | None = None,
        on_stage: Callable[[str, str, dict[str, Any]], None] | None = None,
    ) -> DossierPayload:
        ticker = normalize_symbol(symbol)

        def _emit(event: str, stage: str, detail: dict[str, Any]) -> None:
            if on_stage is not None:
                on_stage(event, stage, detail)

        t0 = time.perf_counter()
        _emit("stage_start", "data_cache", {"label": "Data Cache & SEC/Price/Macro Ingestion"})
        bundle = self.ingestion.ingest_ticker(
            ticker, force_refresh=force_refresh, as_of_date=as_of_date
        )
        cache_hits = sum(1 for f in bundle.freshness if f.cache_hit)
        _emit(
            "stage_complete",
            "data_cache",
            {
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "cache_hits": cache_hits,
                "providers": len(bundle.freshness),
            },
        )

        t1 = time.perf_counter()
        _emit(
            "stage_start",
            "deterministic_quant",
            {"label": "Deterministic Fundamentals, Forensics & Reverse-DCF"},
        )
        bm = bundle.security_master.business_model if bundle.security_master else "operating"
        spot_px = bundle.quote.price if bundle.quote else None
        spot_dt = bundle.quote.as_of_date if bundle.quote else None
        quant = compute_quant_metrics(
            ticker=ticker,
            facts=bundle.financial_facts,
            price_bars=bundle.price_bars,
            business_model=bm,
            spot_price=spot_px,
            spot_date=spot_dt,
            insider_transactions=bundle.insider_transactions,
            as_of_date=as_of_date,
        )
        valuation = compute_valuation(quant)
        _emit(
            "stage_complete",
            "deterministic_quant",
            {
                "elapsed_ms": round((time.perf_counter() - t1) * 1000.0, 1),
                "reporting_basis": quant.reporting_basis,
                "primary_methodology": valuation.primary_methodology,
            },
        )

        t2 = time.perf_counter()
        _emit("stage_start", "hard_risk_gate", {"label": "Non-Overridable Hard Risk Gate"})
        risk_gate = evaluate_hard_risk_gate(
            quant, bundle.filing_chunks, bundle.reconciliation_warnings
        )
        _emit(
            "stage_complete",
            "hard_risk_gate",
            {
                "elapsed_ms": round((time.perf_counter() - t2) * 1000.0, 1),
                "status": risk_gate.status,
                "veto_count": risk_gate.veto_count,
                "caution_count": risk_gate.caution_count,
            },
        )

        t3 = time.perf_counter()
        _emit(
            "stage_start",
            "qualitative_agents",
            {"label": "Qualitative Specialists, Blind Bull/Bear & Claim Verifier"},
        )
        qualitative = run_qualitative_research(bundle, quant, valuation, risk_gate, self.llm_router)
        _emit(
            "stage_complete",
            "qualitative_agents",
            {
                "elapsed_ms": round((time.perf_counter() - t3) * 1000.0, 1),
                "total_claims": qualitative.verification.total_claims,
                "verified_count": qualitative.verification.verified_count,
                "mismatch_count": qualitative.verification.mismatch_count,
            },
        )

        run_id = str(uuid4())
        created_at = datetime.now(UTC)
        primary_cache_ids = self._primary_cache_ids(bundle)
        recent_prices = bundle.price_bars[-260:]
        recent_filings = bundle.filings[:15]

        dossier = DossierPayload(
            run_id=run_id,
            ticker=ticker,
            company_name=bundle.company_name or ticker,
            cik=bundle.cik,
            created_at=created_at,
            as_of_date=as_of_date or bundle.as_of_date,
            is_placeholder_fixture=bundle.is_placeholder_fixture,
            security_master=bundle.security_master,
            quant=quant,
            valuation=valuation,
            risk_gate=risk_gate,
            qualitative=qualitative,
            freshness=bundle.freshness,
            recent_prices=recent_prices,
            recent_filings=recent_filings,
            news_items=bundle.news_items[:12],
            quote=bundle.quote,
            macro_observations=bundle.macro_observations[-24:],
            reconciliation_warnings=bundle.reconciliation_warnings,
            provider_errors=bundle.provider_errors,
            primary_cache_ids=primary_cache_ids,
        )

        self.repo.save_dossier_run(
            DossierRunRecord(
                run_id=run_id,
                ticker=ticker,
                created_at=created_at,
                quant_json={
                    "company_name": dossier.company_name,
                    "cik": dossier.cik,
                    "as_of_date": dossier.as_of_date,
                    "sector": (
                        bundle.security_master.sector if bundle.security_master else "Unclassified"
                    ),
                    "security_master": (
                        bundle.security_master.model_dump(mode="json")
                        if bundle.security_master
                        else None
                    ),
                    "quant": quant.model_dump(mode="json"),
                    "valuation": valuation.model_dump(mode="json"),
                    "recent_prices": [b.model_dump(mode="json") for b in recent_prices],
                    "recent_filings": [f.model_dump(mode="json") for f in recent_filings],
                    "news_items": [n.model_dump(mode="json") for n in dossier.news_items],
                    "quote": bundle.quote.model_dump(mode="json") if bundle.quote else None,
                    "macro_observations": [
                        m.model_dump(mode="json") for m in dossier.macro_observations
                    ],
                    "reconciliation_warnings": bundle.reconciliation_warnings,
                    "provider_errors": bundle.provider_errors,
                    "primary_cache_ids": primary_cache_ids,
                },
                risk_json=risk_gate.model_dump(mode="json"),
                qualitative_json=qualitative.model_dump(mode="json"),
                data_freshness_json={
                    "items": [f.model_dump(mode="json") for f in bundle.freshness]
                },
                is_placeholder_fixture=bundle.is_placeholder_fixture,
            )
        )
        return dossier

    def get_dossier(self, symbol: str) -> DossierPayload | None:
        ticker = normalize_symbol(symbol)
        run = self.repo.get_latest_dossier_run(ticker)
        if run is None:
            return None
        q_wrap = run.quant_json or {}
        sm_raw = q_wrap.get("security_master")
        sm = SecurityMasterRecord.model_validate(sm_raw) if sm_raw else None
        quant = QuantMetricsReport.model_validate(q_wrap["quant"])
        valuation = ValuationReport.model_validate(q_wrap["valuation"])
        risk_gate = RiskGateResult.model_validate(run.risk_json)
        qualitative = QualitativeResearchReport.model_validate(run.qualitative_json)
        fresh_items = [
            ProviderFreshness.model_validate(item)
            for item in (run.data_freshness_json or {}).get("items", [])
        ]
        return DossierPayload(
            run_id=run.run_id,
            ticker=run.ticker,
            company_name=str(q_wrap.get("company_name", run.ticker)),
            cik=str(q_wrap.get("cik", "")),
            created_at=run.created_at,
            as_of_date=q_wrap.get("as_of_date"),
            is_placeholder_fixture=run.is_placeholder_fixture,
            security_master=sm,
            quant=quant,
            valuation=valuation,
            risk_gate=risk_gate,
            qualitative=qualitative,
            freshness=fresh_items,
            recent_prices=[PriceBar.model_validate(p) for p in q_wrap.get("recent_prices", [])],
            recent_filings=[
                FilingMetadata.model_validate(f) for f in q_wrap.get("recent_filings", [])
            ],
            news_items=[NewsItem.model_validate(n) for n in q_wrap.get("news_items", [])],
            quote=QuoteSnapshot.model_validate(q_wrap["quote"]) if q_wrap.get("quote") else None,
            macro_observations=[
                MacroObservation.model_validate(m) for m in q_wrap.get("macro_observations", [])
            ],
            reconciliation_warnings=list(q_wrap.get("reconciliation_warnings", [])),
            provider_errors=dict(q_wrap.get("provider_errors", {})),
            primary_cache_ids=dict(q_wrap.get("primary_cache_ids", {})),
        )

    def recalculate_valuation(
        self, symbol: str, assumptions: ValuationAssumptions
    ) -> RecalculateResponse:
        ticker = normalize_symbol(symbol)
        t0 = time.perf_counter()
        dossier = self.get_dossier(ticker)
        if dossier is None:
            dossier = self.analyze_ticker(ticker)
        valuation = compute_valuation(dossier.quant, assumptions)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return RecalculateResponse(
            ticker=ticker,
            assumptions=assumptions,
            valuation=valuation,
            elapsed_ms=elapsed_ms,
        )

    def get_evidence(
        self, cache_record_id: str, query: str | None = None
    ) -> EvidenceResponse | None:
        record = self.repo.get_cache_record(cache_record_id)
        if record is None:
            return None
        chunks = self.repo.get_chunks_by_cache_record(cache_record_id)
        snippet_map: dict[tuple[str, int], str] = {}
        if query and query.strip():
            hits = self.repo.search_filing_chunks(record.ticker, query.strip(), limit=10)
            for hit in hits:
                if str(hit.get("cache_record_id", "")) == cache_record_id:
                    snippet_map[
                        (str(hit.get("section_title", "")), int(hit.get("chunk_index", 0)))
                    ] = str(hit.get("snippet", ""))
        chunk_dtos = [
            EvidenceChunkSnippet(
                form_type=ch.form_type,
                section_title=ch.section_title,
                filed_at=ch.filed_at,
                chunk_index=ch.chunk_index,
                content=ch.content,
                highlighted_snippet=snippet_map.get((ch.section_title, ch.chunk_index)),
            )
            for ch in chunks
        ]
        preview = record.raw_json
        if isinstance(preview, list) and len(preview) > 15:
            preview = preview[:15]
        return EvidenceResponse(
            cache_record_id=record.id,
            ticker=record.ticker,
            provider=record.provider,
            record_type=record.record_type,
            endpoint_or_accession=record.endpoint_or_accession,
            as_of_date=record.as_of_date,
            filed_at=record.filed_at,
            retrieved_at=record.retrieved_at,
            ttl_seconds=record.ttl_seconds,
            status=record.status,
            summary_text=record.summary_text,
            chunks=chunk_dtos,
            raw_preview=preview,
        )

    def list_theses(self, symbol: str) -> ThesisListResponse:
        ticker = normalize_symbol(symbol)
        checkpoints = self.repo.list_thesis_checkpoints(ticker)
        latest_health = None
        if checkpoints:
            dossier = self.get_dossier(ticker)
            if dossier is not None:
                latest_health = evaluate_thesis_health(
                    checkpoints[0],
                    dossier.quant,
                    dossier.valuation,
                    dossier.risk_gate,
                    recent_filings=dossier.recent_filings,
                )
        return ThesisListResponse(
            ticker=ticker, checkpoints=checkpoints, latest_health=latest_health
        )

    def create_thesis(self, symbol: str, req: ThesisCreateRequest) -> ThesisCheckpoint:
        ticker = normalize_symbol(symbol)
        dossier = self.get_dossier(ticker)
        existing = self.repo.list_thesis_checkpoints(ticker)
        parent = existing[0] if existing and not req.parent_checkpoint_id else None
        if dossier is not None:
            horizon = "medium_term" if req.horizon == "medium_term" else "long_term"
            payload = build_thesis_checkpoint_payload(
                ticker=ticker,
                stance=req.stance,
                quant=dossier.quant,
                valuation=dossier.valuation,
                conviction_notes=req.conviction_notes,
                kpis=req.kpis,
                invalidation_triggers=req.invalidation_triggers,
                catalysts=req.catalysts,
                horizon=horizon,
                supporting_evidence=req.supporting_evidence,
                contradictory_evidence=req.contradictory_evidence,
                run_id=req.run_id or dossier.run_id,
                parent_checkpoint=parent,
            )
            if req.parent_checkpoint_id:
                payload = payload.model_copy(
                    update={"parent_checkpoint_id": req.parent_checkpoint_id}
                )
        else:
            payload = ThesisCheckpointCreate(
                ticker=ticker,
                run_id=req.run_id,
                stance=req.stance,
                conviction_notes=req.conviction_notes,
                kpis=req.kpis,
                invalidation_triggers=req.invalidation_triggers,
                catalysts=req.catalysts,
                horizon=req.horizon,
                supporting_evidence=req.supporting_evidence,
                contradictory_evidence=req.contradictory_evidence,
                parent_checkpoint_id=req.parent_checkpoint_id or (parent.id if parent else None),
            )
        return self.repo.create_thesis_checkpoint(payload)

    def _resolve_universe_tickers(self, requested: list[str]) -> list[str]:
        if requested:
            return sorted({normalize_symbol(t) for t in requested})
        masters = [m.ticker for m in self.repo.list_security_master(active_only=True)]
        if masters:
            return sorted(set(masters))
        if self.settings.ofnir_offline_fixture_mode:
            return sorted(SUPPORTED_FIXTURE_TICKERS)
        runs = [r.ticker for r in self.repo.list_watchlist_runs()]
        return sorted(set(runs))

    def run_discovery(self, req: DiscoveryRequest) -> DiscoveryRunResult:
        tickers = self._resolve_universe_tickers(req.tickers)
        candidates: list[UniverseCandidateInput] = []
        for ticker in tickers:
            bundle = self.ingestion.ingest_ticker(
                ticker, force_refresh=req.force_refresh, as_of_date=req.as_of_date
            )
            bm = bundle.security_master.business_model if bundle.security_master else "operating"
            quant = compute_quant_metrics(
                ticker=ticker,
                facts=bundle.financial_facts,
                price_bars=bundle.price_bars,
                business_model=bm,
                insider_transactions=bundle.insider_transactions,
                as_of_date=req.as_of_date,
            )
            valuation = compute_valuation(quant)
            risk_gate = evaluate_hard_risk_gate(
                quant, bundle.filing_chunks, bundle.reconciliation_warnings
            )
            candidates.append(
                UniverseCandidateInput(
                    ticker=ticker,
                    quant=quant,
                    valuation=valuation,
                    risk_gate=risk_gate,
                    security_master=bundle.security_master,
                )
            )
        return run_opportunity_discovery(candidates, as_of_date=req.as_of_date)

    def upsert_holding(self, req: PortfolioHoldingUpsertRequest) -> PortfolioHolding:
        holding = PortfolioHolding(
            ticker=normalize_symbol(req.ticker),
            shares=req.shares,
            avg_cost=req.avg_cost,
            sector=req.sector,
            business_model=req.business_model,
            acquired_at=req.acquired_at,
            notes=req.notes,
        )
        return self.repo.upsert_portfolio_holding(holding)

    def delete_holding(self, symbol: str) -> bool:
        return self.repo.delete_portfolio_holding(normalize_symbol(symbol))

    def evaluate_portfolio_intelligence(self, req: PortfolioEvaluateRequest) -> PortfolioResponse:
        holdings = self.repo.list_portfolio_holdings()
        tickers = sorted(
            {h.ticker.upper() for h in holdings}
            | {normalize_symbol(t) for t in req.candidate_tickers}
        )
        if not tickers and self.settings.ofnir_offline_fixture_mode:
            tickers = ["ACME", "MSFT", "JPM", "COST"]

        bars_by_ticker: dict[str, list[PriceBar]] = {}
        contexts: list[CandidateResearchContext] = []
        disc_inputs: list[UniverseCandidateInput] = []
        for t in tickers:
            bundle = self.ingestion.ingest_ticker(t, as_of_date=req.as_of_date)
            bars_by_ticker[t] = bundle.price_bars
            bm = bundle.security_master.business_model if bundle.security_master else "operating"
            quant = compute_quant_metrics(
                ticker=t,
                facts=bundle.financial_facts,
                price_bars=bundle.price_bars,
                business_model=bm,
                insider_transactions=bundle.insider_transactions,
                as_of_date=req.as_of_date,
            )
            val = compute_valuation(quant)
            risk = evaluate_hard_risk_gate(
                quant, bundle.filing_chunks, bundle.reconciliation_warnings
            )
            disc_inputs.append(
                UniverseCandidateInput(
                    ticker=t,
                    quant=quant,
                    valuation=val,
                    risk_gate=risk,
                    security_master=bundle.security_master,
                )
            )
            contexts.append(
                CandidateResearchContext(ticker=t, quant=quant, valuation=val, risk_gate=risk)
            )

        if disc_inputs:
            disc = run_opportunity_discovery(disc_inputs, as_of_date=req.as_of_date)
            opp_map = {o.ticker: o for o in disc.opportunities}
            for ctx in contexts:
                ctx.opportunity = opp_map.get(ctx.ticker)

        report = evaluate_portfolio(
            holdings=holdings,
            cash_usd=req.cash_usd,
            price_bars_by_ticker=bars_by_ticker,
            candidates=contexts,
            constraints=req.constraints,
            as_of_date=req.as_of_date,
        )
        return PortfolioResponse(holdings=holdings, report=report)

    def run_validation(self, req: ValidationRunRequest) -> ValidationRunResponse:
        tickers = self._resolve_universe_tickers(req.tickers)
        secs: list[HistoricalSecurityData] = []
        for t in tickers:
            bundle = self.ingestion.ingest_ticker(t)
            secs.append(
                HistoricalSecurityData(
                    ticker=t,
                    facts=bundle.financial_facts,
                    price_bars=bundle.price_bars,
                    filing_chunks=bundle.filing_chunks,
                    insider_transactions=bundle.insider_transactions,
                    security_master=bundle.security_master,
                )
            )
        report = run_walk_forward_validation(secs, strategies=req.strategies, config=req.config)
        persisted_ids: list[str] = []
        if req.persist_to_ledger and report.strategy_results:
            for rec in build_experiment_records(report):
                saved = self.repo.append_validation_experiment(rec)
                persisted_ids.append(saved.experiment_id)
        return ValidationRunResponse(report=report, persisted_experiment_ids=persisted_ids)

    def get_validation_overview(self) -> CalibrationOverviewResponse:
        outcomes = self.repo.list_catalyst_outcomes()
        experiments = self.repo.list_validation_experiments()
        calibration = compute_brier_calibration(outcomes)
        return CalibrationOverviewResponse(
            calibration=calibration,
            outcomes=outcomes,
            experiments=experiments[:50],
        )

    def record_catalyst_outcome(self, req: CatalystOutcomeCreateRequest) -> CatalystOutcomeRecord:
        rec = CatalystOutcomeRecord(
            thesis_checkpoint_id=req.thesis_checkpoint_id,
            ticker=normalize_symbol(req.ticker),
            catalyst_label=req.catalyst_label,
            predicted_probability=req.predicted_probability,
            outcome_occurred=req.outcome_occurred,
            resolved_at=req.resolved_at,
            notes=req.notes,
        )
        return self.repo.append_catalyst_outcome(rec)
