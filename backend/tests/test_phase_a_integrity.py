"""Phase A regression tests for financial data correctness, PIT integrity, and resilience."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from ofnir.config import Settings
from ofnir.providers.fixtures import SUPPORTED_FIXTURE_TICKERS
from ofnir.providers.http_client import fetch_json_with_retry
from ofnir.providers.protocols import (
    FilingsFetchResult,
    FundamentalsFetchResult,
    MacroFetchResult,
    NewsFetchResult,
    PricesFetchResult,
    QuoteFetchResult,
    QuoteSnapshot,
)
from ofnir.providers.sec_edgar import (
    SecEdgarProvider,
    classify_sic_to_sector_and_model,
    parse_form4_xml,
    run_accounting_reconciliation,
)
from ofnir.providers.service import DataIngestionService
from ofnir.providers.tiingo import TiingoPriceProvider
from ofnir.storage.db import init_db
from ofnir.storage.models import (
    CacheRecord,
    FilingChunk,
    FinancialFact,
    MacroObservation,
    PriceBar,
)
from ofnir.storage.repository import StorageRepository


def test_xbrl_ytd_reconstruction_q2_q3_q4_and_canonical_concepts() -> None:
    provider = SecEdgarProvider(user_agent="OfnirTest/0.1 test@example.com")
    payload: dict[str, Any] = {
        "facts": {
            "us-gaap": {
                "NetCashProvidedByUsedInOperatingActivities": {
                    "units": {
                        "USD": [
                            {
                                "fy": 2025,
                                "fp": "Q1",
                                "form": "10-Q",
                                "start": "2025-01-01",
                                "end": "2025-03-31",
                                "filed": "2025-04-30",
                                "accn": "0001-25-000001",
                                "val": 100.0,
                            },
                            {
                                "fy": 2025,
                                "fp": "Q2",
                                "form": "10-Q",
                                "start": "2025-01-01",
                                "end": "2025-06-30",
                                "filed": "2025-07-30",
                                "accn": "0001-25-000002",
                                "val": 230.0,
                            },
                            {
                                "fy": 2025,
                                "fp": "Q3",
                                "form": "10-Q",
                                "start": "2025-01-01",
                                "end": "2025-09-30",
                                "filed": "2025-10-30",
                                "accn": "0001-25-000003",
                                "val": 380.0,
                            },
                            {
                                "fy": 2025,
                                "fp": "FY",
                                "form": "10-K",
                                "start": "2025-01-01",
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "0001-26-000001",
                                "val": 550.0,
                            },
                        ]
                    }
                },
                "LongTermDebtCurrent": {
                    "units": {
                        "USD": [
                            {
                                "fy": 2025,
                                "fp": "FY",
                                "form": "10-K",
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "0001-26-000001",
                                "val": 50.0,
                            }
                        ]
                    }
                },
                "LongTermDebtNoncurrent": {
                    "units": {
                        "USD": [
                            {
                                "fy": 2025,
                                "fp": "FY",
                                "form": "10-K",
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "0001-26-000001",
                                "val": 400.0,
                            }
                        ]
                    }
                },
                "OperatingLeaseLiability": {
                    "units": {
                        "USD": [
                            {
                                "fy": 2025,
                                "fp": "FY",
                                "form": "10-K",
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "0001-26-000001",
                                "val": 75.0,
                            }
                        ]
                    }
                },
                "CashAndCashEquivalentsAtCarryingValue": {
                    "units": {
                        "USD": [
                            {
                                "fy": 2025,
                                "fp": "FY",
                                "form": "10-K",
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "0001-26-000001",
                                "val": 120.0,
                            }
                        ]
                    }
                },
                "ShortTermInvestments": {
                    "units": {
                        "USD": [
                            {
                                "fy": 2025,
                                "fp": "FY",
                                "form": "10-K",
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "0001-26-000001",
                                "val": 80.0,
                            }
                        ]
                    }
                },
                "WeightedAverageNumberOfDilutedSharesOutstanding": {
                    "units": {
                        "shares": [
                            {
                                "fy": 2025,
                                "fp": "FY",
                                "form": "10-K",
                                "start": "2025-01-01",
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "0001-26-000001",
                                "val": 105_000_000.0,
                            }
                        ]
                    }
                },
                "CommonStockSharesOutstanding": {
                    "units": {
                        "shares": [
                            {
                                "fy": 2025,
                                "fp": "FY",
                                "form": "10-K",
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "0001-26-000001",
                                "val": 100_000_000.0,
                            }
                        ]
                    }
                },
            }
        }
    }
    facts = provider.parse_companyfacts_json("ACME", payload, cache_record_id="c1")
    by_key = {(f.metric, f.fiscal_year, f.fiscal_period): f for f in facts}

    assert by_key[("operating_cash_flow", 2025, "Q1")].value == pytest.approx(100.0)
    assert by_key[("operating_cash_flow", 2025, "Q2")].value == pytest.approx(130.0)
    assert by_key[("operating_cash_flow", 2025, "Q2")].is_derived is True
    assert by_key[("operating_cash_flow", 2025, "Q3")].value == pytest.approx(150.0)
    assert by_key[("operating_cash_flow", 2025, "Q4")].value == pytest.approx(170.0)
    assert by_key[("operating_cash_flow", 2025, "Q4")].is_derived is True
    assert by_key[("operating_cash_flow", 2025, "FY")].value == pytest.approx(550.0)

    # Canonical concepts remain cleanly separated and composite totals derived accurately
    assert by_key[("short_term_debt", 2025, "FY")].value == pytest.approx(50.0)
    assert by_key[("long_term_debt", 2025, "FY")].value == pytest.approx(400.0)
    assert by_key[("lease_liabilities", 2025, "FY")].value == pytest.approx(75.0)
    assert by_key[("total_debt", 2025, "FY")].value == pytest.approx(525.0)
    assert by_key[("cash_and_equivalents", 2025, "FY")].value == pytest.approx(120.0)
    assert by_key[("cash_and_short_term_investments", 2025, "FY")].value == pytest.approx(200.0)
    assert by_key[("shares_diluted", 2025, "FY")].value == pytest.approx(105_000_000.0)
    assert by_key[("common_shares_outstanding", 2025, "FY")].value == pytest.approx(100_000_000.0)


def test_accounting_reconciliation_catches_balance_sheet_and_debt_anomalies() -> None:
    bad_facts = [
        FinancialFact(
            ticker="TEST",
            metric="total_assets",
            fiscal_year=2025,
            fiscal_period="FY",
            period_end="2025-12-31",
            filed_at="2026-02-20",
            accession_no="a1",
            value=1000.0,
            cache_record_id="c1",
        ),
        FinancialFact(
            ticker="TEST",
            metric="total_liabilities",
            fiscal_year=2025,
            fiscal_period="FY",
            period_end="2025-12-31",
            filed_at="2026-02-20",
            accession_no="a1",
            value=500.0,
            cache_record_id="c1",
        ),
        FinancialFact(
            ticker="TEST",
            metric="shareholders_equity",
            fiscal_year=2025,
            fiscal_period="FY",
            period_end="2025-12-31",
            filed_at="2026-02-20",
            accession_no="a1",
            value=300.0,
            cache_record_id="c1",
        ),
        FinancialFact(
            ticker="TEST",
            metric="total_debt",
            fiscal_year=2025,
            fiscal_period="FY",
            period_end="2025-12-31",
            filed_at="2026-02-20",
            accession_no="a1",
            value=100.0,
            cache_record_id="c1",
        ),
        FinancialFact(
            ticker="TEST",
            metric="long_term_debt",
            fiscal_year=2025,
            fiscal_period="FY",
            period_end="2025-12-31",
            filed_at="2026-02-20",
            accession_no="a1",
            value=200.0,
            cache_record_id="c1",
        ),
    ]
    warnings = run_accounting_reconciliation(bad_facts)
    assert any("balance sheet mismatch" in w for w in warnings)
    assert any("total_debt" in w for w in warnings)


def test_sec_submissions_multi_form_catalog_and_form4_xml() -> None:
    provider = SecEdgarProvider(user_agent="OfnirTest/0.1 test@example.com")
    submissions_payload: dict[str, Any] = {
        "cik": "789019",
        "name": "MICROSOFT CORP",
        "sic": "7372",
        "sicDescription": "SERVICES-PREPACKAGED SOFTWARE",
        "fiscalYearEnd": "0630",
        "filings": {
            "recent": {
                "accessionNumber": ["a1", "a2", "a3", "a4", "a5", "a6"],
                "form": ["10-K", "10-Q", "8-K", "4", "DEF 14A", "UPLOAD"],
                "filingDate": [
                    "2025-07-30",
                    "2025-10-30",
                    "2025-10-28",
                    "2025-11-05",
                    "2025-10-15",
                    "2025-09-01",
                ],
                "acceptanceDateTime": ["2025-07-30T16:00:00Z"] * 6,
                "reportDate": ["2025-06-30", "2025-09-30", "2025-10-28", "", "", ""],
                "primaryDocument": ["msft-10k.htm"] * 6,
                "items": ["", "", ["2.02", "9.01"], "", "", ""],
                "primaryDocDescription": ["10-K", "10-Q", "8-K", "Form 4", "Proxy", "Ignored"],
            }
        },
    }
    name, sector, industry, model, fye, filings = provider.parse_submissions_json(
        "MSFT", submissions_payload
    )
    assert name == "MICROSOFT CORP"
    assert sector == "Technology"
    assert model == "software"
    assert fye == "0630"
    assert {f.form_type for f in filings} == {"10-K", "10-Q", "8-K", "4", "DEF 14A"}
    assert classify_sic_to_sector_and_model("6021") == ("Financials", "bank")
    assert classify_sic_to_sector_and_model("6798") == ("Real Estate", "reit")

    form4_xml = """
    <ownershipDocument>
      <reportingOwner>
        <reportingOwnerId><rptOwnerName>Jane Doe</rptOwnerName></reportingOwnerId>
        <reportingOwnerRelationship>
          <isDirector>0</isDirector>
          <isOfficer>1</isOfficer>
          <isTenPercentOwner>0</isTenPercentOwner>
          <officerTitle>CFO</officerTitle>
        </reportingOwnerRelationship>
      </reportingOwner>
      <nonDerivativeTable>
        <nonDerivativeTransaction>
          <transactionDate><value>2025-11-04</value></transactionDate>
          <transactionCoding><transactionCode>P</transactionCode></transactionCoding>
          <transactionAmounts>
            <transactionShares><value>5000</value></transactionShares>
            <transactionPricePerShare><value>410.25</value></transactionPricePerShare>
            <transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode>
          </transactionAmounts>
          <postTransactionAmounts>
            <sharesOwnedFollowingTransaction><value>45000</value></sharesOwnedFollowingTransaction>
          </postTransactionAmounts>
          <ownershipNature>
            <directOrIndirectOwnership><value>D</value></directOrIndirectOwnership>
          </ownershipNature>
        </nonDerivativeTransaction>
      </nonDerivativeTable>
    </ownershipDocument>
    """
    txns = parse_form4_xml("MSFT", "a4", "2025-11-05", form4_xml)
    assert len(txns) == 1
    assert txns[0].insider_name == "Jane Doe"
    assert txns[0].is_officer is True
    assert txns[0].transaction_code == "P"
    assert txns[0].shares == pytest.approx(5000.0)
    assert txns[0].price_per_share == pytest.approx(410.25)


def test_pit_queries_prevent_lookahead_and_restatement_leakage(tmp_path: Path) -> None:
    repo = StorageRepository(tmp_path / "pit.db")
    rec = CacheRecord(
        ticker="MSFT",
        provider="sec_edgar",
        record_type="fundamentals",
        as_of_date="2025-06-30",
        content_hash="h1",
    )
    repo.commit_fundamentals_snapshot(
        rec,
        [
            FinancialFact(
                ticker="MSFT",
                metric="revenue",
                fiscal_year=2024,
                fiscal_period="FY",
                period_end="2024-06-30",
                filed_at="2024-07-30",
                accession_no="acc-24",
                value=245_000.0,
                cache_record_id="",
            ),
            FinancialFact(
                ticker="MSFT",
                metric="revenue",
                fiscal_year=2024,
                fiscal_period="FY",
                period_end="2024-06-30",
                filed_at="2025-07-30",
                accession_no="acc-25",
                value=246_500.0,
                cache_record_id="",
            ),
        ],
    )

    pit_2024 = repo.get_financial_facts("MSFT", as_of_date="2024-12-31", deduplicate_latest=True)
    assert len(pit_2024) == 1
    assert pit_2024[0].value == pytest.approx(245_000.0)

    pit_2025 = repo.get_financial_facts("MSFT", as_of_date="2025-12-31", deduplicate_latest=True)
    assert len(pit_2025) == 1
    assert pit_2025[0].value == pytest.approx(246_500.0)

    # ALFRED macro vintage PIT test
    mrec = CacheRecord(
        ticker="__MACRO__",
        provider="fred",
        record_type="macro",
        as_of_date="2025-05-01",
        content_hash="m1",
    )
    repo.commit_macro_snapshot(
        mrec,
        [
            MacroObservation(
                series_id="CPIAUCSL",
                obs_date="2025-01-01",
                realtime_start="2025-02-12",
                value=310.0,
                cache_record_id="",
            ),
            MacroObservation(
                series_id="CPIAUCSL",
                obs_date="2025-01-01",
                realtime_start="2025-06-15",
                value=310.8,
                cache_record_id="",
            ),
        ],
    )
    early_macro = repo.get_macro_observations(
        "CPIAUCSL", as_of_date="2025-03-01", latest_vintage_only=True
    )
    assert len(early_macro) == 1
    assert early_macro[0].value == pytest.approx(310.0)
    revised_macro = repo.get_macro_observations(
        "CPIAUCSL", as_of_date="2025-07-01", latest_vintage_only=True
    )
    assert revised_macro[0].value == pytest.approx(310.8)


def test_atomic_snapshot_rollback_and_status_gating(tmp_path: Path) -> None:
    repo = StorageRepository(tmp_path / "atomic.db")
    failed_rec = CacheRecord(
        ticker="MSFT",
        provider="tiingo",
        record_type="prices",
        as_of_date="2026-11-28",
        content_hash="err1",
        status="failed",
        error_message="HTTP 503",
    )
    repo.append_cache_record(failed_rec)
    assert repo.get_latest_fresh_cache("MSFT", "tiingo", "prices") is None

    # Verify legacy v1 DB migrates cleanly on init_db
    legacy_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(legacy_path))
    conn.executescript(
        """
        CREATE TABLE cache_records (
            id TEXT PRIMARY KEY, ticker TEXT NOT NULL, provider TEXT NOT NULL,
            record_type TEXT NOT NULL, endpoint_or_accession TEXT NOT NULL DEFAULT '',
            as_of_date TEXT NOT NULL, filed_at TEXT, retrieved_at TEXT NOT NULL,
            ttl_seconds INTEGER NOT NULL, content_hash TEXT NOT NULL,
            raw_json TEXT NOT NULL, summary_text TEXT NOT NULL DEFAULT ''
        );
        INSERT INTO cache_records VALUES (
            'old-1', 'MSFT', 'tiingo', 'prices', '', '2026-01-01', NULL,
            '2026-01-01T00:00:00+00:00', 3600, 'h', '{}', 'old'
        );
        """
    )
    conn.commit()
    conn.close()
    migrated_conn = init_db(legacy_path)
    try:
        row = migrated_conn.execute(
            "SELECT status FROM cache_records WHERE id = 'old-1'"
        ).fetchone()
        assert row is not None and row[0] == "complete"
    finally:
        migrated_conn.close()


def test_split_drift_triggers_full_price_resync(tmp_path: Path) -> None:
    repo = StorageRepository(tmp_path / "split.db")
    settings = Settings(ofnir_db_path=tmp_path / "split.db", ofnir_offline_fixture_mode=False)

    class _SplitPriceProvider:
        provider_name = "mock_tiingo"

        def __init__(self) -> None:
            self.calls: list[str | None] = []
            self.split_occurred = False

        def fetch_prices(self, ticker: str, start_date: str | None = None) -> PricesFetchResult:
            self.calls.append(start_date)
            if not self.split_occurred:
                return PricesFetchResult(
                    as_of_date="2026-06-07",
                    bars=[
                        PriceBar(
                            ticker=ticker,
                            trade_date="2026-06-07",
                            open=1000.0,
                            high=1010.0,
                            low=990.0,
                            close=1000.0,
                            adj_close=1000.0,
                            volume=1_000_000,
                            cache_record_id="",
                        )
                    ],
                )
            if start_date is not None:
                # Delta bar on split ex-date reports split_factor=10.0
                return PricesFetchResult(
                    as_of_date="2026-06-10",
                    bars=[
                        PriceBar(
                            ticker=ticker,
                            trade_date="2026-06-10",
                            open=100.0,
                            high=103.0,
                            low=99.0,
                            close=102.0,
                            adj_close=102.0,
                            volume=10_000_000,
                            cache_record_id="",
                            split_factor=10.0,
                        )
                    ],
                )
            # Full re-sync returns retroactively split-adjusted historical bar
            return PricesFetchResult(
                as_of_date="2026-06-10",
                bars=[
                    PriceBar(
                        ticker=ticker,
                        trade_date="2026-06-07",
                        open=1000.0,
                        high=1010.0,
                        low=990.0,
                        close=1000.0,
                        adj_close=100.0,
                        volume=1_000_000,
                        cache_record_id="",
                    ),
                    PriceBar(
                        ticker=ticker,
                        trade_date="2026-06-10",
                        open=100.0,
                        high=103.0,
                        low=99.0,
                        close=102.0,
                        adj_close=102.0,
                        volume=10_000_000,
                        cache_record_id="",
                        split_factor=10.0,
                    ),
                ],
            )

    class _StubFilings:
        provider_name = "stub_sec"

        def fetch_filings(self, ticker: str) -> FilingsFetchResult:
            return FilingsFetchResult(
                as_of_date="2026-06-07",
                company_name=ticker,
                chunks=[
                    FilingChunk(
                        cache_record_id="",
                        ticker=ticker,
                        form_type="10-K",
                        section_title="Item 7",
                        filed_at="2026-03-01",
                        chunk_index=0,
                        content="Healthy operations.",
                    )
                ],
            )

    class _StubFundamentals:
        provider_name = "stub_xbrl"

        def fetch_fundamentals(self, ticker: str) -> FundamentalsFetchResult:
            return FundamentalsFetchResult(as_of_date="2026-06-07")

    class _StubNews:
        provider_name = "stub_news"

        def fetch_news(self, ticker: str) -> NewsFetchResult:
            return NewsFetchResult(as_of_date="2026-06-07")

        def fetch_quote(self, ticker: str) -> QuoteFetchResult:
            return QuoteFetchResult(
                as_of_date="2026-06-07",
                quote=QuoteSnapshot(
                    ticker=ticker, price=102.0, as_of_date="2026-06-07", source="stub_news"
                ),
            )

    class _StubMacro:
        provider_name = "stub_macro"

        def fetch_macro(self, series_ids: list[str] | None = None) -> MacroFetchResult:
            del series_ids
            return MacroFetchResult(as_of_date="2026-06-07")

    price_prov = _SplitPriceProvider()
    svc = DataIngestionService(
        repo=repo,
        settings=settings,
        filings_provider=_StubFilings(),
        fundamentals_provider=_StubFundamentals(),
        price_provider=price_prov,
        news_provider=_StubNews(),
        macro_provider=_StubMacro(),
    )
    t0 = datetime(2026, 6, 7, 12, 0, tzinfo=UTC)
    svc.ingest_ticker("NVDA", now_utc=t0)
    assert repo.get_price_bars("NVDA")[0].adj_close == pytest.approx(1000.0)

    price_prov.split_occurred = True
    svc.ingest_ticker("NVDA", force_refresh=True, now_utc=t0 + timedelta(days=3))
    assert price_prov.calls == [None, "2026-06-08", None]
    bars = repo.get_price_bars("NVDA")
    assert len(bars) == 2
    # Pre-split adj_close is now consistently rebased to 100.0 (no false -90% crash)
    assert bars[0].adj_close == pytest.approx(100.0)
    assert bars[1].adj_close == pytest.approx(102.0)


def test_http_retry_handles_429_and_graceful_provider_degradation(tmp_path: Path) -> None:
    sleeps: list[float] = []

    class _FlakyResp:
        def __init__(self, status_code: int, payload: Any, headers: dict[str, str] | None = None):
            self.status_code = status_code
            self._payload = payload
            self.headers = httpx.Headers(headers or {})

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                req = httpx.Request("GET", "https://example.invalid")
                resp = httpx.Response(self.status_code, request=req)
                raise httpx.HTTPStatusError("error", request=req, response=resp)

        def json(self) -> Any:
            return self._payload

    class _FlakyClient:
        def __init__(self) -> None:
            self.responses = [
                _FlakyResp(429, {}, {"Retry-After": "1.5"}),
                _FlakyResp(200, {"ok": True}),
            ]

        def get(self, *_args: Any, **_kwargs: Any) -> _FlakyResp:
            return self.responses.pop(0)

    res = fetch_json_with_retry(
        "https://example.invalid/data",
        http_client=_FlakyClient(),  # type: ignore[arg-type]
        sleep_fn=sleeps.append,
    )
    assert res == {"ok": True}
    assert sleeps == [1.5]

    # Provider failure on news does not abort ingestion of fundamentals/prices
    repo = StorageRepository(tmp_path / "degraded.db")
    settings = Settings(ofnir_db_path=tmp_path / "degraded.db", ofnir_offline_fixture_mode=False)

    class _BrokenNews:
        provider_name = "broken_news"

        def fetch_news(self, ticker: str) -> NewsFetchResult:
            del ticker
            raise RuntimeError("Finnhub 503")

        def fetch_quote(self, ticker: str) -> QuoteFetchResult:
            del ticker
            raise RuntimeError("Finnhub 503")

    from ofnir.providers.fixtures import (
        FixtureFilingsProvider,
        FixtureFundamentalsProvider,
        FixtureMacroProvider,
        FixturePriceProvider,
    )

    svc = DataIngestionService(
        repo=repo,
        settings=settings,
        filings_provider=FixtureFilingsProvider(),
        fundamentals_provider=FixtureFundamentalsProvider(),
        price_provider=FixturePriceProvider(),
        news_provider=_BrokenNews(),
        macro_provider=FixtureMacroProvider(),
    )
    bundle = svc.ingest_ticker("MSFT")
    assert len(bundle.financial_facts) > 30
    assert len(bundle.price_bars) >= 200
    assert "news" in bundle.provider_errors
    assert "quote" in bundle.provider_errors
    assert bundle.quote is None


def test_tiingo_extracts_corporate_actions_and_skips_zero_bars() -> None:
    class _Resp:
        def __init__(self, payload: Any) -> None:
            self._payload = payload
            self.status_code = 200
            self.headers = httpx.Headers()

        def raise_for_status(self) -> None:
            return None

        def json(self) -> Any:
            return self._payload

    class _Client:
        def get(self, *_args: Any, **_kwargs: Any) -> _Resp:
            return _Resp(
                [
                    {"date": "2025-05-01", "close": 0.0},
                    {
                        "date": "2025-05-02T00:00:00.000Z",
                        "open": 100.0,
                        "high": 105.0,
                        "low": 99.0,
                        "close": 104.0,
                        "adjClose": 104.0,
                        "volume": 1_000_000,
                        "splitFactor": 2.0,
                        "divCash": 0.50,
                    },
                ]
            )

    provider = TiingoPriceProvider(api_key="demo", http_client=_Client())  # type: ignore[arg-type]
    res = provider.fetch_prices("ACME")
    assert res.skipped_invalid_bars == 1
    assert len(res.bars) == 1
    assert {a.action_type for a in res.corporate_actions} == {"split", "dividend"}


def test_expanded_offline_fixture_universe_ingests_cleanly(tmp_path: Path) -> None:
    repo = StorageRepository(tmp_path / "universe.db")
    settings = Settings(ofnir_db_path=tmp_path / "universe.db", ofnir_offline_fixture_mode=True)
    svc = DataIngestionService(repo=repo, settings=settings)
    assert {"MSFT", "VETO", "COST", "ACME", "JPM", "NOVA", "TRAP", "PLD"}.issubset(
        SUPPORTED_FIXTURE_TICKERS
    )
    for ticker in sorted(SUPPORTED_FIXTURE_TICKERS):
        bundle = svc.ingest_ticker(ticker)
        assert bundle.security_master is not None
        assert len(bundle.financial_facts) >= 50
        assert len(bundle.price_bars) == 260
        assert len(bundle.filings) >= 3
