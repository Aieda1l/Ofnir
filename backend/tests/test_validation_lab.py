"""Phase C tests: walk-forward Validation Lab, paper portfolios, and PIT leak checks."""

from __future__ import annotations

from pathlib import Path

import pytest
from ofnir.config import Settings
from ofnir.providers.fixtures import SUPPORTED_FIXTURE_TICKERS
from ofnir.providers.service import DataIngestionService
from ofnir.storage.db import init_db
from ofnir.storage.repository import StorageRepository
from ofnir.validation import (
    HistoricalSecurityData,
    ValidationConfig,
    build_experiment_records,
    execute_paper_portfolio_rebalance,
    run_walk_forward_validation,
)


def _load_historical_universe(
    tmp_path: Path,
) -> tuple[StorageRepository, list[HistoricalSecurityData]]:
    db_path = tmp_path / "val_lab.db"
    init_db(db_path)
    repo = StorageRepository(db_path)
    svc = DataIngestionService(
        repo, Settings(ofnir_db_path=db_path, ofnir_offline_fixture_mode=True)
    )
    secs: list[HistoricalSecurityData] = []
    for t in sorted(SUPPORTED_FIXTURE_TICKERS):
        b = svc.ingest_ticker(t, force_refresh=True)
        secs.append(
            HistoricalSecurityData(
                ticker=t,
                facts=b.financial_facts,
                price_bars=b.price_bars,
                filing_chunks=b.filing_chunks,
                insider_transactions=b.insider_transactions,
                security_master=b.security_master,
            )
        )
    return repo, secs


def test_walk_forward_compares_all_six_strategies_and_persists_ledger(tmp_path: Path) -> None:
    """Verify all 6 strategies run reproducibly, disclose biases, and persist to ledger."""
    repo, secs = _load_historical_universe(tmp_path)
    cfg = ValidationConfig(
        initial_capital_usd=100_000.0,
        rebalance_every_n_days=42,
        top_k=3,
        min_history_bars=80,
    )
    report = run_walk_forward_validation(secs, config=cfg)

    expected_strategies = {
        "passive_index",
        "equal_weight",
        "value_quality",
        "qvm_multifactor",
        "qvm_with_risk_gate",
        "full_ofnir",
    }
    assert set(report.strategy_results.keys()) == expected_strategies
    assert len(report.leaderboard_by_sharpe) == 6
    assert any("SURVIVORSHIP BIAS" in d for d in report.bias_disclosures)

    # Risk-gated strategies must never buy VETO
    for gated_id in ("qvm_with_risk_gate", "full_ofnir"):
        run = report.strategy_results[gated_id]
        assert all(tr.ticker != "VETO" for tr in run.trades)
        assert run.metrics.trading_days > 100
        assert run.metrics.final_equity_usd > 0.0
        assert run.metrics.max_drawdown <= 0.0

    # Persist experiment ledger records
    records = build_experiment_records(report)
    assert len(records) == 6
    for rec in records:
        repo.append_validation_experiment(rec)
    persisted = repo.list_validation_experiments()
    assert len(persisted) == 6
    assert len(repo.list_validation_experiments(strategy_id="full_ofnir")) == 1


def test_walk_forward_no_lookahead_leakage(tmp_path: Path) -> None:
    """Mutating prices after a cutoff date must not alter equity or trades on/before cutoff."""
    _, secs = _load_historical_universe(tmp_path)
    cfg = ValidationConfig(rebalance_every_n_days=40, top_k=3, min_history_bars=80)
    base = run_walk_forward_validation(secs, strategies=["passive_index", "full_ofnir"], config=cfg)
    base_curve = base.strategy_results["full_ofnir"].equity_curve
    cutoff_idx = len(base_curve) // 2
    cutoff_date = base_curve[cutoff_idx].trade_date

    # Shock every bar strictly AFTER cutoff_date by 5x
    mutated_secs: list[HistoricalSecurityData] = []
    for sec in secs:
        new_bars = [
            b.model_copy(
                update={
                    "open": b.open * 5.0,
                    "high": b.high * 5.0,
                    "low": b.low * 5.0,
                    "close": b.close * 5.0,
                    "adj_close": b.adj_close * 5.0,
                }
            )
            if b.trade_date > cutoff_date
            else b
            for b in sec.price_bars
        ]
        mutated_secs.append(sec.model_copy(update={"price_bars": new_bars}))

    shocked = run_walk_forward_validation(
        mutated_secs, strategies=["passive_index", "full_ofnir"], config=cfg
    )
    shocked_curve = shocked.strategy_results["full_ofnir"].equity_curve

    for i in range(cutoff_idx + 1):
        assert base_curve[i].trade_date == shocked_curve[i].trade_date
        assert base_curve[i].equity_usd == shocked_curve[i].equity_usd


def test_prospective_paper_portfolio_accounting_and_persistence(tmp_path: Path) -> None:
    """Verify exact cash/cost accounting invariants and SQLite persistence across rebalances."""
    db_path = tmp_path / "paper.db"
    init_db(db_path)
    repo = StorageRepository(db_path)

    snap1, trades1 = execute_paper_portfolio_rebalance(
        portfolio_name="ofnir_live_paper",
        strategy_id="full_ofnir",
        as_of_date="2026-11-01",
        target_weights={"ACME": 0.50, "MSFT": 0.40},
        prices={"ACME": 80.0, "MSFT": 400.0},
        initial_capital_usd=100_000.0,
        commission_bps=5.0,
        slippage_bps=10.0,
    )
    for tr in trades1:
        repo.append_paper_trade(tr)
    repo.append_paper_portfolio_snapshot(snap1)

    total_costs1 = sum(tr.commission_usd + tr.slippage_usd for tr in trades1)
    assert total_costs1 > 0.0
    # Exact accounting identity: initial_capital - costs == total_value after immediate rebalance
    assert snap1.total_value_usd == pytest.approx(100_000.0 - total_costs1, abs=0.05)
    assert snap1.cash_usd >= 9_800.0

    # Second rebalance at higher ACME price, trimming ACME and adding JPM
    snap2, trades2 = execute_paper_portfolio_rebalance(
        portfolio_name="ofnir_live_paper",
        strategy_id="full_ofnir",
        as_of_date="2026-12-01",
        target_weights={"ACME": 0.30, "MSFT": 0.30, "JPM": 0.30},
        prices={"ACME": 100.0, "MSFT": 400.0, "JPM": 225.0},
        previous_snapshot=snap1,
        initial_capital_usd=100_000.0,
    )
    for tr in trades2:
        repo.append_paper_trade(tr)
    repo.append_paper_portfolio_snapshot(snap2)

    assert snap2.cumulative_return > 0.10
    assert len(repo.list_paper_portfolio_snapshots("ofnir_live_paper")) == 2
    assert len(repo.list_paper_trades("ofnir_live_paper")) == len(trades1) + len(trades2)
