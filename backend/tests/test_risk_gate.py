"""Phase B tests: context-aware Hard Risk Gate, negation scans, and missing-data safety."""

from __future__ import annotations

from pathlib import Path

from ofnir.config import Settings
from ofnir.providers.service import DataIngestionService
from ofnir.quant import QuantMetricsReport, compute_quant_metrics
from ofnir.risk import evaluate_hard_risk_gate
from ofnir.storage.db import init_db
from ofnir.storage.models import FilingChunk
from ofnir.storage.repository import StorageRepository


def _chunk(text: str, cache_id: str = "filing_cache_99") -> FilingChunk:
    return FilingChunk(
        ticker="TEST",
        accession_no="0000000001-26-000001",
        form_type="10-K",
        filed_at="2026-02-20",
        section_title="Item 7 MD&A",
        chunk_index=0,
        content=text,
        cache_record_id=cache_id,
    )


def test_fixture_universe_risk_gate_verdicts(tmp_path: Path) -> None:
    """Verify VETO, CAUTION, and CLEAR verdicts across the multi-sector offline fixture universe."""
    db_path = tmp_path / "risk.db"
    init_db(db_path)
    repo = StorageRepository(db_path)
    svc = DataIngestionService(
        repo, Settings(ofnir_db_path=db_path, ofnir_offline_fixture_mode=True)
    )

    statuses: dict[str, str] = {}
    veto_res = None
    for ticker in ("MSFT", "ACME", "COST", "JPM", "PLD", "NOVA", "TRAP", "VETO"):
        bundle = svc.ingest_ticker(ticker, force_refresh=True)
        bm = bundle.security_master.business_model if bundle.security_master else "operating"
        quant = compute_quant_metrics(
            ticker=ticker,
            facts=bundle.financial_facts,
            price_bars=bundle.price_bars,
            business_model=bm,
            insider_transactions=bundle.insider_transactions,
        )
        res = evaluate_hard_risk_gate(quant, bundle.filing_chunks, bundle.reconciliation_warnings)
        statuses[ticker] = res.status
        assert res.is_overridable is False
        if ticker == "VETO":
            veto_res = res

    assert statuses["VETO"] == "VETO"
    assert veto_res is not None and veto_res.veto_count >= 3
    assert any(f.code == "GOING_CONCERN_WARNING" for f in veto_res.flags)
    assert statuses["TRAP"] == "CAUTION"
    assert statuses["NOVA"] == "CAUTION"
    for clean_ticker in ("MSFT", "ACME", "COST", "JPM", "PLD"):
        assert statuses[clean_ticker] == "CLEAR"


def test_negation_aware_going_concern_and_material_weakness() -> None:
    """Negated boilerplate must not trip gates; affirmative language must trip with citation."""
    healthy = QuantMetricsReport(
        ticker="SAFE",
        business_model="operating",
        reporting_basis="FY",
        data_completeness=0.95,
        current_price=100.0,
        revenue=1000.0,
        net_income=150.0,
        shareholders_equity=600.0,
        operating_cash_flow=180.0,
        interest_coverage=12.0,
        net_debt_to_ebitda=0.8,
        current_ratio=2.2,
        share_dilution_1y=0.005,
    )
    negated_chunks = [
        _chunk(
            "Management concluded there is no substantial doubt regarding the company's "
            "ability to continue as a going concern for the next twelve months. "
            "Our internal controls had no material weaknesses as of December 31, 2025."
        )
    ]
    clean_res = evaluate_hard_risk_gate(healthy, negated_chunks)
    assert clean_res.status == "CLEAR"
    assert not any(
        f.code in ("GOING_CONCERN_WARNING", "MATERIAL_WEAKNESS") for f in clean_res.flags
    )

    affirmative_chunks = [
        _chunk(
            "These recurring operating losses raise substantial doubt about the company's "
            "ability to continue as a going concern. Management identified a material weakness "
            "in revenue recognition controls.",
            cache_id="sec_10k_distress_1",
        )
    ]
    distress_res = evaluate_hard_risk_gate(healthy, affirmative_chunks)
    assert distress_res.status == "VETO"
    gc_flag = next(f for f in distress_res.flags if f.code == "GOING_CONCERN_WARNING")
    assert gc_flag.cache_record_id == "sec_10k_distress_1"
    assert any(f.code == "MATERIAL_WEAKNESS" for f in distress_res.flags)


def test_insufficient_data_never_defaults_to_clear() -> None:
    """Missing core inputs must return INSUFFICIENT_DATA, never CLEAR."""
    sparse = QuantMetricsReport(
        ticker="SPARSE",
        business_model="operating",
        reporting_basis="INSUFFICIENT",
        data_completeness=0.20,
    )
    res = evaluate_hard_risk_gate(sparse)
    assert res.status == "INSUFFICIENT_DATA"
    assert res.status != "CLEAR"
    assert len(res.missing_required_inputs) >= 1


def test_bank_capital_thresholds_override_operating_leverage_rules() -> None:
    """Thinly capitalized bank triggers VETO via equity/assets; strong bank clears."""
    weak_bank = QuantMetricsReport(
        ticker="WEAKB",
        business_model="bank",
        reporting_basis="FY",
        data_completeness=0.90,
        current_price=50.0,
        revenue=500.0,
        net_income=60.0,
        shareholders_equity=350.0,
        equity_to_assets=0.035,
    )
    res_weak = evaluate_hard_risk_gate(weak_bank)
    assert res_weak.status == "VETO"
    assert any(f.code == "BANK_THIN_CAPITAL_RATIO" for f in res_weak.flags)

    strong_bank = QuantMetricsReport(
        ticker="STRONGB",
        business_model="bank",
        reporting_basis="FY",
        data_completeness=0.90,
        current_price=150.0,
        revenue=1500.0,
        net_income=300.0,
        shareholders_equity=950.0,
        equity_to_assets=0.095,
    )
    res_strong = evaluate_hard_risk_gate(strong_bank)
    assert res_strong.status == "CLEAR"
