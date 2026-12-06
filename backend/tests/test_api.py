"""Phase E backend tests: FastAPI REST + native SSE workstation API contracts."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from ofnir.api import create_app
from ofnir.config import Settings


def _parse_sse_events(raw_text: str) -> list[tuple[str, dict[str, object]]]:
    events: list[tuple[str, dict[str, object]]] = []
    current_event = "message"
    data_lines: list[str] = []
    for line in raw_text.splitlines():
        if line.startswith("event:"):
            current_event = line.split(":", 1)[1].strip()
        elif line.startswith("data:"):
            data_lines.append(line.split(":", 1)[1].strip())
        elif line == "" and data_lines:
            payload = json.loads("\n".join(data_lines))
            events.append((current_event, payload))
            current_event = "message"
            data_lines = []
    if data_lines:
        events.append((current_event, json.loads("\n".join(data_lines))))
    return events


def _make_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        ofnir_db_path=tmp_path / "api_test.db",
        ofnir_offline_fixture_mode=True,
    )
    return TestClient(create_app(settings))


def test_api_health_watchlist_sse_dossier_recalc_evidence_and_thesis(tmp_path: Path) -> None:
    """Verify core vertical slice endpoints end-to-end in offline fixture mode."""
    client = _make_client(tmp_path)

    # 1. Health & Watchlist
    health = client.get("/api/health")
    assert health.status_code == 200
    h_data = health.json()
    assert h_data["status"] == "ok"
    assert h_data["wal_mode"] is True
    assert h_data["offline_fixture_mode"] is True
    assert "MSFT" in h_data["available_fixture_tickers"]
    assert "VETO" in h_data["available_fixture_tickers"]
    assert "chatgpt2api" in h_data["providers_configured"]
    assert h_data["primary_llm"].startswith("offline_deterministic:")
    assert h_data["secondary_llm"].startswith("offline_deterministic:")

    wl = client.get("/api/watchlist")
    assert wl.status_code == 200
    assert len(wl.json()) == 8

    # 2. Missing dossier returns 404 before analysis
    assert client.get("/api/tickers/MSFT/dossier").status_code == 404
    assert client.get("/api/tickers/BAD$$$/dossier").status_code == 400

    # 3. SSE Analyze pipeline for MSFT
    sse_resp = client.post("/api/tickers/MSFT/analyze", json={"force_refresh": True})
    assert sse_resp.status_code == 200
    assert "text/event-stream" in sse_resp.headers["content-type"]
    events = _parse_sse_events(sse_resp.text)
    event_names = [e[0] for e in events]
    assert "stage_start" in event_names
    assert "stage_complete" in event_names
    assert event_names[-1] == "dossier_ready"
    ready_payload = events[-1][1]
    assert ready_payload["ticker"] == "MSFT"
    assert ready_payload["risk_gate_status"] == "CLEAR"

    # 4. Persisted Dossier retrieval
    dos_resp = client.get("/api/tickers/MSFT/dossier")
    assert dos_resp.status_code == 200
    dossier = dos_resp.json()
    assert dossier["ticker"] == "MSFT"
    assert dossier["risk_gate"]["status"] == "CLEAR"
    assert dossier["qualitative"]["verification"]["all_citations_valid"] is True
    assert len(dossier["valuation"]["reverse_dcf"]["sensitivity_grid"]) == 25

    # 5. Instant Reverse-DCF Recalculation
    recalc = client.post(
        "/api/tickers/MSFT/recalculate",
        json={"discount_rate": 0.085, "terminal_multiple": 18.0, "projection_years": 5},
    )
    assert recalc.status_code == 200
    r_data = recalc.json()
    assert r_data["ticker"] == "MSFT"
    assert r_data["valuation"]["fair_value_base"] > dossier["valuation"]["fair_value_base"]

    # 6. Evidence Drawer provenance + FTS5 highlight
    filing_cid = dossier["primary_cache_ids"]["filings"]
    ev_resp = client.get(f"/api/evidence/{filing_cid}", params={"q": "cloud"})
    assert ev_resp.status_code == 200
    ev_data = ev_resp.json()
    assert ev_data["cache_record_id"] == filing_cid
    assert ev_data["ticker"] == "MSFT"
    assert len(ev_data["chunks"]) >= 1
    assert client.get("/api/evidence/nonexistent-id").status_code == 404

    # 7. Immutable Thesis Checkpoint create + list + health
    t_post = client.post(
        "/api/tickers/MSFT/theses",
        json={
            "stance": "Watch",
            "conviction_notes": "Great cloud business; waiting for better entry.",
            "kpis": [
                {"name": "ROIC Floor", "metric_key": "roic", "operator": ">=", "target": 0.25}
            ],
            "invalidation_triggers": ["ROIC drops below 18%"],
            "catalysts": [{"label": "AI margin expansion", "probability": 0.65}],
            "horizon": "long_term",
        },
    )
    assert t_post.status_code == 200
    ckpt = t_post.json()
    assert ckpt["version"] == 1
    assert ckpt["stance"] == "Watch"

    t_list = client.get("/api/tickers/MSFT/theses")
    assert t_list.status_code == 200
    t_data = t_list.json()
    assert len(t_data["checkpoints"]) == 1
    assert t_data["latest_health"] is not None
    assert t_data["latest_health"]["thesis_intact_but_expensive"] is True

    # 8. VETO ticker surfaces non-overridable VETO status
    veto_sse = client.post("/api/tickers/VETO/analyze", json={})
    assert veto_sse.status_code == 200
    veto_events = _parse_sse_events(veto_sse.text)
    assert veto_events[-1][0] == "dossier_ready"
    assert veto_events[-1][1]["risk_gate_status"] == "VETO"


def test_api_discovery_portfolio_and_validation_lab(tmp_path: Path) -> None:
    """Verify discovery, portfolio holdings/evaluation, and validation lab endpoints."""
    client = _make_client(tmp_path)

    # 1. Discovery screen across all 8 fixture tickers
    disc = client.post("/api/discovery/screen", json={})
    assert disc.status_code == 200
    d_data = disc.json()
    assert d_data["universe_size"] == 8
    assert d_data["ranked_long_term"][0] == "ACME"
    assert "TRAP" in d_data["potential_value_traps"]
    assert "VETO" not in d_data["research_queue"]

    # 2. Portfolio holdings CRUD + intelligence evaluation
    p_add = client.post(
        "/api/portfolio/holdings",
        json={
            "ticker": "ACME",
            "shares": 200,
            "avg_cost": 70.0,
            "sector": "Industrials",
            "business_model": "operating",
            "acquired_at": "2024-05-01",
        },
    )
    assert p_add.status_code == 200
    p_eval = client.post(
        "/api/portfolio/evaluate",
        json={"cash_usd": 30000.0, "candidate_tickers": ["MSFT", "VETO"]},
    )
    assert p_eval.status_code == 200
    p_data = p_eval.json()
    assert len(p_data["holdings"]) == 1
    assert p_data["report"]["total_value_usd"] > 40000.0
    assert len(p_data["report"]["stress_tests"]) == 4

    p_del = client.delete("/api/portfolio/holdings/ACME")
    assert p_del.status_code == 200
    assert p_del.json()["deleted"] is True

    # 3. Validation lab run + catalyst outcome + calibration overview
    val_run = client.post(
        "/api/validation/run",
        json={
            "tickers": ["ACME", "MSFT", "JPM", "VETO"],
            "strategies": ["passive_index", "qvm_with_risk_gate", "full_ofnir"],
            "config": {"rebalance_every_n_days": 42, "top_k": 2, "min_history_bars": 80},
            "persist_to_ledger": True,
        },
    )
    assert val_run.status_code == 200
    v_data = val_run.json()
    assert len(v_data["persisted_experiment_ids"]) == 3
    assert "full_ofnir" in v_data["report"]["strategy_results"]

    out_post = client.post(
        "/api/validation/outcomes",
        json={
            "thesis_checkpoint_id": "ckpt-demo-1",
            "ticker": "ACME",
            "catalyst_label": "Industrial margin inflection",
            "predicted_probability": 0.75,
            "outcome_occurred": True,
            "resolved_at": "2026-11-15",
        },
    )
    assert out_post.status_code == 200

    overview = client.get("/api/validation/overview")
    assert overview.status_code == 200
    ov_data = overview.json()
    assert ov_data["calibration"]["sample_count"] == 1
    assert len(ov_data["experiments"]) == 3
