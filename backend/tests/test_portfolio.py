"""Phase C tests: portfolio intelligence, covariance shrinkage, stress tests, and actions."""

from __future__ import annotations

from pathlib import Path

import pytest
from ofnir.config import Settings
from ofnir.discovery import UniverseCandidateInput, run_opportunity_discovery
from ofnir.portfolio import (
    CandidateResearchContext,
    PortfolioConstraints,
    compute_shrunk_covariance,
    evaluate_portfolio,
)
from ofnir.providers.service import DataIngestionService
from ofnir.quant import compute_quant_metrics, compute_valuation
from ofnir.risk import evaluate_hard_risk_gate
from ofnir.storage.db import init_db
from ofnir.storage.models import PortfolioHolding
from ofnir.storage.repository import StorageRepository


def test_portfolio_intelligence_limits_stress_and_veto_exit(tmp_path: Path) -> None:
    """Verify concentration caps, shrunk covariance, VETO exit, and undervalued Buy."""
    db_path = tmp_path / "port.db"
    init_db(db_path)
    repo = StorageRepository(db_path)
    svc = DataIngestionService(
        repo, Settings(ofnir_db_path=db_path, ofnir_offline_fixture_mode=True)
    )

    tickers = ("MSFT", "ACME", "JPM", "COST", "VETO")
    bars_by_ticker = {}
    contexts: list[CandidateResearchContext] = []
    disc_inputs: list[UniverseCandidateInput] = []
    for t in tickers:
        b = svc.ingest_ticker(t, force_refresh=True)
        bars_by_ticker[t] = b.price_bars
        bm = b.security_master.business_model if b.security_master else "operating"
        q = compute_quant_metrics(
            ticker=t,
            facts=b.financial_facts,
            price_bars=b.price_bars,
            business_model=bm,
            insider_transactions=b.insider_transactions,
        )
        v = compute_valuation(q)
        r = evaluate_hard_risk_gate(q, b.filing_chunks, b.reconciliation_warnings)
        disc_inputs.append(
            UniverseCandidateInput(
                ticker=t,
                quant=q,
                valuation=v,
                risk_gate=r,
                security_master=b.security_master,
            )
        )
        contexts.append(CandidateResearchContext(ticker=t, quant=q, valuation=v, risk_gate=r))

    disc = run_opportunity_discovery(disc_inputs)
    opp_map = {o.ticker: o for o in disc.opportunities}
    for ctx in contexts:
        ctx.opportunity = opp_map[ctx.ticker]

    # Hold concentrated MSFT (>20% cap), JPM (long-term lot), and VETO (must trigger Exit)
    holdings = [
        PortfolioHolding(
            ticker="MSFT",
            shares=100.0,
            avg_cost=300.0,
            sector="Technology",
            business_model="software",
            acquired_at="2024-01-10",
        ),
        PortfolioHolding(
            ticker="JPM",
            shares=80.0,
            avg_cost=180.0,
            sector="Financials",
            business_model="bank",
            acquired_at="2024-06-01",
        ),
        PortfolioHolding(
            ticker="VETO",
            shares=500.0,
            avg_cost=15.0,
            sector="Technology",
            business_model="distressed",
            acquired_at="2026-06-01",
        ),
    ]
    for h in holdings:
        repo.upsert_portfolio_holding(h)
    assert len(repo.list_portfolio_holdings()) == 3

    report = evaluate_portfolio(
        holdings=repo.list_portfolio_holdings(),
        cash_usd=20_000.0,
        price_bars_by_ticker=bars_by_ticker,
        candidates=contexts,
        constraints=PortfolioConstraints(max_position_weight=0.25, max_sector_weight=0.40),
        as_of_date="2026-12-03",
    )

    assert report.total_value_usd > 80_000.0
    assert len(report.positions) == 3
    assert any("MSFT" in alert for alert in report.concentration_alerts)
    assert any("Technology" in alert for alert in report.concentration_alerts)
    assert report.covariance.portfolio_annualized_volatility is not None
    assert report.covariance.portfolio_annualized_volatility > 0.0
    assert len(report.stress_tests) == 4
    assert all(s.estimated_portfolio_return < 0.0 for s in report.stress_tests)

    dec_map = {d.ticker: d for d in report.decisions}
    assert dec_map["VETO"].action == "Exit"
    assert dec_map["VETO"].target_weight == 0.0
    assert dec_map["MSFT"].action == "Reduce"
    assert dec_map["MSFT"].estimated_tax_impact_usd > 0.0
    assert dec_map["ACME"].action == "Buy"
    assert dec_map["ACME"].target_weight > 0.0

    assert repo.delete_portfolio_holding("VETO") is True
    assert len(repo.list_portfolio_holdings()) == 2


def test_shrunk_covariance_symmetry_and_diversification() -> None:
    """Shrunk covariance matrix must be symmetric with diversification ratio >= 1."""
    rets = {
        "AAA": {f"2026-01-{d:02d}": (0.01 if d % 2 == 0 else -0.008) for d in range(1, 29)},
        "BBB": {f"2026-01-{d:02d}": (-0.009 if d % 2 == 0 else 0.011) for d in range(1, 29)},
    }
    cov = compute_shrunk_covariance(rets, {"AAA": 0.5, "BBB": 0.5}, shrinkage_intensity=0.3)
    assert cov.shrunk_covariance_matrix["AAA"]["BBB"] == pytest.approx(
        cov.shrunk_covariance_matrix["BBB"]["AAA"]
    )
    assert cov.effective_n_positions == pytest.approx(2.0)
    assert cov.diversification_ratio is not None and cov.diversification_ratio >= 1.0
