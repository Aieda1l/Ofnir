"""Phase B tests: opportunity discovery, eligibility filters, and archetype detection."""

from __future__ import annotations

from pathlib import Path

from ofnir.config import Settings
from ofnir.discovery import (
    EligibilityConfig,
    UniverseCandidateInput,
    evaluate_eligibility,
    run_opportunity_discovery,
)
from ofnir.providers.fixtures import SUPPORTED_FIXTURE_TICKERS
from ofnir.providers.service import DataIngestionService
from ofnir.quant import QuantMetricsReport, compute_quant_metrics, compute_valuation
from ofnir.quant.fundamentals import PriceMomentumMetrics
from ofnir.risk import evaluate_hard_risk_gate
from ofnir.storage.db import init_db
from ofnir.storage.models import SecurityMasterRecord
from ofnir.storage.repository import StorageRepository


def _build_offline_candidates(tmp_path: Path) -> list[UniverseCandidateInput]:
    db_path = tmp_path / "disc.db"
    init_db(db_path)
    repo = StorageRepository(db_path)
    svc = DataIngestionService(
        repo, Settings(ofnir_db_path=db_path, ofnir_offline_fixture_mode=True)
    )
    candidates: list[UniverseCandidateInput] = []
    for ticker in sorted(SUPPORTED_FIXTURE_TICKERS):
        bundle = svc.ingest_ticker(ticker, force_refresh=True)
        bm = bundle.security_master.business_model if bundle.security_master else "operating"
        quant = compute_quant_metrics(
            ticker=ticker,
            facts=bundle.financial_facts,
            price_bars=bundle.price_bars,
            business_model=bm,
            insider_transactions=bundle.insider_transactions,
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
    return candidates


def test_offline_universe_discovery_rankings_and_archetypes(tmp_path: Path) -> None:
    """Verify deterministic 8-ticker screening, archetype detection, and VETO exclusion."""
    candidates = _build_offline_candidates(tmp_path)
    result = run_opportunity_discovery(candidates, as_of_date="2026-12-03")

    assert result.universe_size == 8
    assert result.eligible_count == 8
    assert result.vetoed_count == 1
    assert result.is_provisional is True
    assert "provisional" in result.provisional_disclaimer.lower()

    # ACME is an undervalued compounder with insider cluster buying -> #1 overall
    assert "ACME" in result.undervalued_compounders
    assert result.ranked_long_term[0] == "ACME"
    assert result.ranked_medium_term[0] == "ACME"
    assert result.research_queue[0] == "ACME"

    # TRAP is explicitly detected as a value trap and quality deterioration
    assert "TRAP" in result.potential_value_traps
    assert "TRAP" in result.quality_deteriorations

    # VETO is strictly gated to the bottom and excluded from research queue
    assert result.ranked_long_term[-1] == "VETO"
    assert result.ranked_medium_term[-1] == "VETO"
    assert "VETO" not in result.research_queue

    by_ticker = {o.ticker: o for o in result.opportunities}
    assert "catalyst_insider_cluster" in by_ticker["ACME"].archetypes.tags
    assert "high_quality_expensive" in by_ticker["MSFT"].archetypes.tags
    assert by_ticker["VETO"].research_priority_tier == "excluded_risk_veto"
    # Technology sector has multiple peers (MSFT, NOVA, VETO)
    assert by_ticker["MSFT"].peer_comparison.sector_peer_count >= 2
    assert "NOVA" in by_ticker["MSFT"].peer_comparison.peer_tickers


def test_discovery_order_invariance(tmp_path: Path) -> None:
    """Permuting candidate input order must yield identical scores and rankings."""
    candidates = _build_offline_candidates(tmp_path)
    forward = run_opportunity_discovery(candidates)
    reversed_run = run_opportunity_discovery(list(reversed(candidates)))
    assert forward.ranked_medium_term == reversed_run.ranked_medium_term
    assert forward.ranked_long_term == reversed_run.ranked_long_term
    assert forward.research_queue == reversed_run.research_queue
    assert [o.model_dump() for o in forward.opportunities] == [
        o.model_dump() for o in reversed_run.opportunities
    ]


def test_eligibility_filters_reject_illiquid_delisted_and_incomplete() -> None:
    """Delisted, penny-stock, illiquid, or incomplete securities must fail eligibility."""
    bad_quant = QuantMetricsReport(
        ticker="PENNY",
        business_model="operating",
        reporting_basis="INSUFFICIENT",
        current_price=1.25,
        data_completeness=0.30,
        momentum=PriceMomentumMetrics(avg_daily_dollar_volume_20d=50_000.0),
    )
    delisted_sm = SecurityMasterRecord(
        ticker="PENNY",
        cik="0000099999",
        company_name="Penny Delisted Corp",
        sector="Industrials",
        industry="Misc",
        business_model="operating",
        status="delisted",
        delisted_date="2025-11-01",
    )
    res = evaluate_eligibility(bad_quant, delisted_sm, EligibilityConfig())
    assert res.eligible is False
    assert len(res.exclusion_reasons) == 5
