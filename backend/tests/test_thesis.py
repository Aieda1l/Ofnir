"""Phase C tests: versioned falsifiable theses, health monitoring, and Brier calibration."""

from __future__ import annotations

from pathlib import Path

import pytest
from ofnir.config import Settings
from ofnir.providers.service import DataIngestionService
from ofnir.quant import compute_quant_metrics, compute_valuation
from ofnir.risk import evaluate_hard_risk_gate
from ofnir.storage.db import init_db
from ofnir.storage.models import CatalystOutcomeRecord
from ofnir.storage.repository import StorageRepository
from ofnir.thesis import (
    build_thesis_checkpoint_payload,
    compute_brier_calibration,
    evaluate_thesis_health,
)


def test_thesis_versioning_and_health_monitoring_states(tmp_path: Path) -> None:
    """Verify immutable versioning, volatility-only vs. invalidation, and valuation excess."""
    db_path = tmp_path / "thesis.db"
    init_db(db_path)
    repo = StorageRepository(db_path)
    svc = DataIngestionService(
        repo, Settings(ofnir_db_path=db_path, ofnir_offline_fixture_mode=True)
    )

    acme = svc.ingest_ticker("ACME", force_refresh=True)
    acme_q = compute_quant_metrics(
        "ACME",
        acme.financial_facts,
        acme.price_bars,
        business_model="operating",
        insider_transactions=acme.insider_transactions,
    )
    acme_v = compute_valuation(acme_q)
    acme_r = evaluate_hard_risk_gate(acme_q, acme.filing_chunks)

    # Must reject thesis without invalidation triggers
    with pytest.raises(ValueError, match="invalidation trigger"):
        build_thesis_checkpoint_payload(
            ticker="ACME",
            stance="Buy",
            quant=acme_q,
            valuation=acme_v,
            conviction_notes="Missing triggers",
            kpis=[],
            invalidation_triggers=[],
            catalysts=[],
        )

    payload_v1 = build_thesis_checkpoint_payload(
        ticker="ACME",
        stance="Buy",
        quant=acme_q,
        valuation=acme_v,
        conviction_notes="Undervalued industrial compounder with insider buying.",
        kpis=[
            {"name": "ROIC Floor", "metric_key": "roic", "operator": ">=", "target": 0.15},
            {
                "name": "Revenue Growth",
                "metric_key": "revenue_growth_1y",
                "operator": ">=",
                "target": 0.05,
            },
        ],
        invalidation_triggers=["ROIC drops below 12%", "Hard Risk Gate VETO"],
        catalysts=[{"label": "Margin expansion", "probability": 0.70, "horizon_months": 12}],
        supporting_evidence=["Insider cluster purchases", "20%+ ROIC"],
    )
    ckpt_v1 = repo.create_thesis_checkpoint(payload_v1)
    assert ckpt_v1.version == 1
    assert ckpt_v1.parent_checkpoint_id is None

    # Version 2 links to parent without overwriting version 1
    payload_v2 = build_thesis_checkpoint_payload(
        ticker="ACME",
        stance="Buy",
        quant=acme_q,
        valuation=acme_v,
        conviction_notes="Reaffirmed after quarterly review.",
        kpis=payload_v1.kpis,
        invalidation_triggers=payload_v1.invalidation_triggers,
        catalysts=payload_v1.catalysts,
        parent_checkpoint=ckpt_v1,
    )
    ckpt_v2 = repo.create_thesis_checkpoint(payload_v2)
    assert ckpt_v2.version == 2
    assert ckpt_v2.parent_checkpoint_id == ckpt_v1.id
    history = repo.list_thesis_checkpoints("ACME")
    assert len(history) == 2
    assert {c.version for c in history} == {1, 2}

    # 1. Healthy thesis with KPIs met -> strengthened
    healthy = evaluate_thesis_health(ckpt_v2, acme_q, acme_v, acme_r, recent_filings=acme.filings)
    assert healthy.impact_status == "strengthened"
    assert healthy.recommended_stance == "Buy"
    assert all(k.status == "met" for k in healthy.kpi_evaluations)

    # 2. Price drop (-20%) with intact fundamentals -> volatility only, not impaired
    ckpt_higher_entry = ckpt_v2.model_copy(
        update={
            "valuation_snapshot": {
                **ckpt_v2.valuation_snapshot,
                "price_at_checkpoint": (acme_q.current_price or 80.0) * 1.25,
            }
        }
    )
    vol_only = evaluate_thesis_health(ckpt_higher_entry, acme_q, acme_v, acme_r)
    assert vol_only.price_volatility_only is True
    assert vol_only.fundamental_deterioration_detected is False
    assert vol_only.recommended_stance == "Buy"

    # 3. Intact business priced excessively -> overvalued_thesis_intact
    msft = svc.ingest_ticker("MSFT", force_refresh=True)
    msft_q = compute_quant_metrics(
        "MSFT", msft.financial_facts, msft.price_bars, business_model="software"
    )
    msft_v = compute_valuation(msft_q)
    msft_r = evaluate_hard_risk_gate(msft_q, msft.filing_chunks)
    msft_ckpt = repo.create_thesis_checkpoint(
        build_thesis_checkpoint_payload(
            ticker="MSFT",
            stance="Hold",
            quant=msft_q,
            valuation=msft_v,
            conviction_notes="High quality cloud compounder.",
            kpis=[{"name": "ROIC", "metric_key": "roic", "operator": ">=", "target": 0.25}],
            invalidation_triggers=["ROIC below 18%"],
            catalysts=[],
        )
    )
    expensive_health = evaluate_thesis_health(msft_ckpt, msft_q, msft_v, msft_r)
    assert expensive_health.impact_status == "overvalued_thesis_intact"
    assert expensive_health.thesis_intact_but_expensive is True
    assert expensive_health.recommended_stance == "Reduce"

    # 4. Hard Risk Gate VETO -> invalidated & Exit
    veto = svc.ingest_ticker("VETO", force_refresh=True)
    veto_q = compute_quant_metrics(
        "VETO", veto.financial_facts, veto.price_bars, business_model="distressed"
    )
    veto_v = compute_valuation(veto_q)
    veto_r = evaluate_hard_risk_gate(veto_q, veto.filing_chunks)
    inv_health = evaluate_thesis_health(ckpt_v2, veto_q, veto_v, veto_r)
    assert inv_health.impact_status == "invalidated"
    assert inv_health.recommended_stance == "Exit"
    assert len(inv_health.triggered_invalidations) >= 1


def test_brier_calibration_persistence_and_accuracy(tmp_path: Path) -> None:
    """Verify Brier score, climatology skill score, and SQLite persistence."""
    db_path = tmp_path / "cal.db"
    init_db(db_path)
    repo = StorageRepository(db_path)

    records = [
        CatalystOutcomeRecord(
            thesis_checkpoint_id="ckpt-1",
            ticker="ACME",
            catalyst_label="Margin expansion",
            predicted_probability=0.80,
            outcome_occurred=True,
            resolved_at="2026-06-01",
        ),
        CatalystOutcomeRecord(
            thesis_checkpoint_id="ckpt-2",
            ticker="MSFT",
            catalyst_label="Cloud growth >15%",
            predicted_probability=0.90,
            outcome_occurred=True,
            resolved_at="2026-07-01",
        ),
        CatalystOutcomeRecord(
            thesis_checkpoint_id="ckpt-3",
            ticker="TRAP",
            catalyst_label="Turnaround succeeds",
            predicted_probability=0.20,
            outcome_occurred=False,
            resolved_at="2026-08-01",
        ),
        CatalystOutcomeRecord(
            thesis_checkpoint_id="ckpt-4",
            ticker="VETO",
            catalyst_label="Refinancing closes",
            predicted_probability=0.10,
            outcome_occurred=False,
            resolved_at="2026-09-01",
        ),
    ]
    for rec in records:
        repo.append_catalyst_outcome(rec)

    loaded = repo.list_catalyst_outcomes()
    assert len(loaded) == 4
    cal = compute_brier_calibration(loaded)
    assert cal.sample_count == 4
    # ((0.2^2 + 0.1^2 + 0.2^2 + 0.1^2) / 4) = 0.025
    assert cal.brier_score == pytest.approx(0.025, abs=1e-4)
    assert cal.skill_score_vs_climatology == pytest.approx(0.90, abs=1e-4)
    assert cal.base_rate == pytest.approx(0.50, abs=1e-4)
