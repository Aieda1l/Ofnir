from __future__ import annotations

import ast
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from ofnir.config import Settings
from ofnir.providers.finnhub import FinnhubNewsProvider
from ofnir.providers.protocols import (
    FilingsFetchResult,
    FundamentalsFetchResult,
    MacroFetchResult,
    NewsFetchResult,
    NewsItem,
    PricesFetchResult,
    QuoteFetchResult,
    QuoteSnapshot,
)
from ofnir.providers.rate_limit import TokenBucketRateLimiter
from ofnir.providers.sec_edgar import SecEdgarProvider
from ofnir.providers.service import DataIngestionService
from ofnir.storage.models import (
    FilingChunk,
    FinancialFact,
    MacroObservation,
    PriceBar,
)
from ofnir.storage.repository import StorageRepository

FORBIDDEN_OUTSIDE_PROVIDERS = {
    "edgar",
    "httpx",
    "anthropic",
    "openai",
    "google.genai",
}


def test_zero_vendor_sdk_imports_outside_providers() -> None:
    ofnir_root = Path(__file__).resolve().parents[1] / "ofnir"
    violations: list[str] = []

    for py_file in ofnir_root.rglob("*.py"):
        rel_parts = py_file.relative_to(ofnir_root).parts
        if "providers" in rel_parts:
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if (
                        alias.name in FORBIDDEN_OUTSIDE_PROVIDERS
                        or top in FORBIDDEN_OUTSIDE_PROVIDERS
                    ):
                        violations.append(f"{py_file.relative_to(ofnir_root)}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                if node.module in FORBIDDEN_OUTSIDE_PROVIDERS or top in FORBIDDEN_OUTSIDE_PROVIDERS:
                    violations.append(f"{py_file.relative_to(ofnir_root)}: from {node.module}")
                for alias in node.names:
                    qualified = f"{node.module}.{alias.name}"
                    if qualified in FORBIDDEN_OUTSIDE_PROVIDERS:
                        violations.append(
                            f"{py_file.relative_to(ofnir_root)}: "
                            f"from {node.module} import {alias.name}"
                        )

    assert violations == []


class _CountingFilingsProvider:
    provider_name = "mock_sec"

    def __init__(self) -> None:
        self.calls = 0

    def fetch_filings(self, ticker: str) -> FilingsFetchResult:
        self.calls += 1
        return FilingsFetchResult(
            as_of_date="2025-06-30",
            filed_at="2025-07-30",
            endpoint_or_accession="0000950170-25-000001",
            raw_json={"ticker": ticker, "form": "10-K"},
            summary_text="Mock 10-K filing",
            company_name=f"{ticker} Corp.",
            cik="0000789019",
            chunks=[
                FilingChunk(
                    cache_record_id="",
                    ticker=ticker,
                    form_type="10-K",
                    section_title="Item 7. MD&A",
                    filed_at="2025-07-30",
                    chunk_index=0,
                    content="Cloud revenue grew 22% year over year with strong operating leverage.",
                )
            ],
        )


class _CountingFundamentalsProvider:
    provider_name = "mock_xbrl"

    def __init__(self) -> None:
        self.calls = 0

    def fetch_fundamentals(self, ticker: str) -> FundamentalsFetchResult:
        self.calls += 1
        return FundamentalsFetchResult(
            as_of_date="2025-06-30",
            filed_at="2025-07-30",
            endpoint_or_accession="companyfacts/CIK0000789019.json",
            raw_json={"entityName": f"{ticker} Corp."},
            summary_text="Mock XBRL facts",
            facts=[
                FinancialFact(
                    ticker=ticker,
                    metric="revenue",
                    fiscal_year=2025,
                    fiscal_period="FY",
                    period_end="2025-06-30",
                    filed_at="2025-07-30",
                    accession_no="0000950170-25-000001",
                    value=250_000_000_000.0,
                    unit="USD",
                    cache_record_id="",
                )
            ],
        )


class _CountingPriceProvider:
    provider_name = "mock_tiingo"

    def __init__(self) -> None:
        self.calls = 0
        self.seen_start_dates: list[str | None] = []

    def fetch_prices(self, ticker: str, start_date: str | None = None) -> PricesFetchResult:
        self.calls += 1
        self.seen_start_dates.append(start_date)
        return PricesFetchResult(
            as_of_date="2026-11-28",
            endpoint_or_accession=f"/tiingo/daily/{ticker}/prices",
            raw_json=[{"date": "2026-11-28", "adjClose": 420.0}],
            summary_text="Mock EOD prices",
            bars=[
                PriceBar(
                    ticker=ticker,
                    trade_date="2026-11-28",
                    open=418.0,
                    high=422.0,
                    low=417.0,
                    close=420.0,
                    adj_close=420.0,
                    volume=20_000_000,
                    cache_record_id="",
                )
            ],
        )


class _CountingNewsProvider:
    provider_name = "mock_finnhub"

    def __init__(self) -> None:
        self.news_calls = 0
        self.quote_calls = 0

    def fetch_news(self, ticker: str) -> NewsFetchResult:
        self.news_calls += 1
        return NewsFetchResult(
            as_of_date="2026-11-28",
            endpoint_or_accession="/company-news",
            raw_json=[{"id": 101, "headline": "Cloud expansion continues"}],
            summary_text="Mock Finnhub news",
            items=[
                NewsItem(
                    provider_article_id="101",
                    ticker=ticker,
                    headline="Cloud expansion continues",
                    summary="Enterprise demand remained resilient in Q1.",
                    source="Reuters",
                    url="https://example.com/news/101",
                    published_at="2026-11-28T14:00:00Z",
                    cache_record_id="",
                )
            ],
        )

    def fetch_quote(self, ticker: str) -> QuoteFetchResult:
        self.quote_calls += 1
        return QuoteFetchResult(
            as_of_date="2026-11-28",
            endpoint_or_accession="/quote",
            raw_json={"c": 420.0},
            summary_text="Mock Finnhub quote",
            quote=QuoteSnapshot(
                ticker=ticker,
                price=420.0,
                as_of_date="2026-11-28",
                source="mock_finnhub",
                cache_record_id="",
            ),
        )


class _CountingMacroProvider:
    provider_name = "mock_fred"

    def __init__(self) -> None:
        self.calls = 0

    def fetch_macro(self, series_ids: list[str] | None = None) -> MacroFetchResult:
        self.calls += 1
        return MacroFetchResult(
            as_of_date="2026-11-28",
            endpoint_or_accession="/fred/series/observations",
            raw_json={"DGS10": 4.25},
            summary_text="Mock FRED macro",
            observations=[
                MacroObservation(
                    series_id="DGS10",
                    obs_date="2026-11-27",
                    realtime_start="2026-11-28",
                    value=4.25,
                    cache_record_id="",
                )
            ],
        )


def test_ttl_cache_hit_makes_zero_outbound_calls(tmp_path: Path) -> None:
    repo = StorageRepository(tmp_path / "ofnir.db")
    settings = Settings(ofnir_db_path=tmp_path / "ofnir.db", ofnir_offline_fixture_mode=False)

    filings = _CountingFilingsProvider()
    fundamentals = _CountingFundamentalsProvider()
    prices = _CountingPriceProvider()
    news = _CountingNewsProvider()
    macro = _CountingMacroProvider()

    service = DataIngestionService(
        repo=repo,
        settings=settings,
        filings_provider=filings,
        fundamentals_provider=fundamentals,
        price_provider=prices,
        news_provider=news,
        macro_provider=macro,
    )

    t0 = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
    first = service.ingest_ticker("MSFT", now_utc=t0)
    assert filings.calls == 1
    assert fundamentals.calls == 1
    assert prices.calls == 1
    assert news.news_calls == 1
    assert news.quote_calls == 1
    assert macro.calls == 1
    assert all(not f.cache_hit for f in first.freshness)

    # Second run within TTL must make ZERO external calls
    t1 = datetime(2026, 11, 29, 12, 5, tzinfo=UTC)
    second = service.ingest_ticker("MSFT", now_utc=t1)
    assert filings.calls == 1
    assert fundamentals.calls == 1
    assert prices.calls == 1
    assert news.news_calls == 1
    assert news.quote_calls == 1
    assert macro.calls == 1
    assert all(f.cache_hit for f in second.freshness)
    assert len(second.financial_facts) == 1
    assert len(second.price_bars) == 1
    assert len(second.filing_chunks) == 1
    assert len(second.news_items) == 1
    assert len(second.macro_observations) == 1

    # Force refresh triggers incremental delta start_date for prices
    service.ingest_ticker("MSFT", force_refresh=True, now_utc=t1)
    assert prices.calls == 2
    assert prices.seen_start_dates == [None, "2026-11-29"]


def test_xbrl_preserves_point_in_time_filed_dates(tmp_path: Path) -> None:
    repo = StorageRepository(tmp_path / "ofnir.db")
    provider = SecEdgarProvider(user_agent="OfnirTest/0.1 test@example.com")
    sample_companyfacts: dict[str, Any] = {
        "cik": 789019,
        "entityName": "Microsoft Corp",
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            {
                                "fy": 2024,
                                "fp": "FY",
                                "form": "10-K",
                                "end": "2024-06-30",
                                "filed": "2024-07-30",
                                "accn": "0000950170-24-000001",
                                "val": 245_122_000_000,
                            },
                            {
                                "fy": 2024,
                                "fp": "FY",
                                "form": "10-K",
                                "end": "2024-06-30",
                                "filed": "2025-07-30",
                                "accn": "0000950170-25-000001",
                                "val": 245_300_000_000,
                            },
                        ]
                    }
                }
            }
        },
    }
    cache_id = repo.append_cache_record(
        provider.build_cache_record("MSFT", "fundamentals", "2025-06-30", "2025-07-30", "test")
    )
    facts = provider.parse_companyfacts_json("MSFT", sample_companyfacts, cache_record_id=cache_id)
    assert len(facts) == 2
    repo.upsert_financial_facts(facts)

    persisted = repo.get_financial_facts("MSFT")
    assert len(persisted) == 2
    assert [(f.filed_at, f.accession_no, f.value) for f in persisted] == [
        ("2024-07-30", "0000950170-24-000001", 245_122_000_000.0),
        ("2025-07-30", "0000950170-25-000001", 245_300_000_000.0),
    ]


def test_finnhub_forbids_paid_candle_endpoint() -> None:
    provider = FinnhubNewsProvider(api_key="demo-key")
    with pytest.raises(ValueError, match="stock/candle"):
        provider.validate_endpoint_path("/stock/candle")
    with pytest.raises(ValueError, match="stock/candle"):
        provider.validate_endpoint_path("stock/candle?symbol=MSFT")


def test_sec_edgar_requires_user_agent() -> None:
    with pytest.raises(ValueError, match="OFNIR_SEC_USER_AGENT"):
        SecEdgarProvider(user_agent="")
    with pytest.raises(ValueError, match="OFNIR_SEC_USER_AGENT"):
        SecEdgarProvider(user_agent="   ")


def test_token_bucket_rate_limiter_enforces_bounds() -> None:
    with pytest.raises(ValueError):
        TokenBucketRateLimiter(rate_per_sec=0.0, capacity=1.0)
    limiter = TokenBucketRateLimiter(rate_per_sec=8.0, capacity=2.0)
    assert limiter.try_acquire() is True
    assert limiter.try_acquire() is True
    assert limiter.try_acquire() is False


def test_offline_fixture_ingestion_seeds_msft_and_veto_with_fts5_chunks(tmp_path: Path) -> None:
    repo = StorageRepository(tmp_path / "ofnir.db")
    settings = Settings(ofnir_db_path=tmp_path / "ofnir.db", ofnir_offline_fixture_mode=True)
    service = DataIngestionService(repo=repo, settings=settings)

    msft = service.ingest_ticker("msft")
    assert msft.ticker == "MSFT"
    assert msft.is_placeholder_fixture is True
    assert len(msft.financial_facts) >= 30
    assert len(msft.price_bars) >= 30
    assert len(msft.filing_chunks) >= 3
    assert len(msft.news_items) >= 2
    assert any(obs.series_id == "DGS10" for obs in msft.macro_observations)

    veto = service.ingest_ticker("VETO")
    assert veto.ticker == "VETO"
    assert veto.is_placeholder_fixture is True
    gc_hits = repo.search_filing_chunks("VETO", "going concern", limit=5)
    assert len(gc_hits) >= 1
    assert "<mark>" in gc_hits[0]["snippet"]

    # Unsupported ticker in offline fixture mode raises clear ValueError
    with pytest.raises(ValueError, match="offline fixture mode"):
        service.ingest_ticker("UNKNOWN_TICKER")


class _FakeResponse:
    def __init__(self, payload: Any) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self._payload


class _FakeHttpClient:
    def __init__(self, responses: dict[str, Any] | list[Any]) -> None:
        self._responses = responses
        self.requests: list[tuple[str, dict[str, Any] | None, dict[str, str] | None]] = []

    def get(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> _FakeResponse:
        del timeout
        self.requests.append((url, params, headers))
        if isinstance(self._responses, list):
            return _FakeResponse(self._responses.pop(0))
        for key, payload in self._responses.items():
            if key in url:
                return _FakeResponse(payload)
        raise AssertionError(f"Unexpected URL: {url}")


def test_xbrl_comparative_years_and_ytd_duration_filtering() -> None:
    provider = SecEdgarProvider(user_agent="OfnirTest/0.1 test@example.com")
    payload: dict[str, Any] = {
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            {
                                "fy": 2025,
                                "fp": "FY",
                                "form": "10-K",
                                "start": "2022-07-01",
                                "end": "2023-06-30",
                                "filed": "2025-07-30",
                                "accn": "0000950170-25-000001",
                                "val": 211_915_000_000,
                            },
                            {
                                "fy": 2025,
                                "fp": "FY",
                                "form": "10-K",
                                "start": "2023-07-01",
                                "end": "2024-06-30",
                                "filed": "2025-07-30",
                                "accn": "0000950170-25-000001",
                                "val": 245_122_000_000,
                            },
                            {
                                "fy": 2025,
                                "fp": "FY",
                                "form": "10-K",
                                "start": "2024-07-01",
                                "end": "2025-06-30",
                                "filed": "2025-07-30",
                                "accn": "0000950170-25-000001",
                                "val": 281_724_000_000,
                            },
                            {
                                "fy": 2025,
                                "fp": "Q3",
                                "form": "10-Q",
                                "start": "2024-07-01",
                                "end": "2025-03-31",
                                "filed": "2025-04-30",
                                "accn": "0000950170-25-000009",
                                "val": 200_000_000_000,
                            },
                            {
                                "fy": 2025,
                                "fp": "Q3",
                                "form": "10-Q",
                                "start": "2025-01-01",
                                "end": "2025-03-31",
                                "filed": "2025-04-30",
                                "accn": "0000950170-25-000009",
                                "val": 70_000_000_000,
                            },
                        ]
                    }
                }
            }
        }
    }
    facts = provider.parse_companyfacts_json("MSFT", payload, cache_record_id="c1")
    fy_map = {(f.fiscal_year, f.fiscal_period): f.value for f in facts}
    assert fy_map[(2023, "FY")] == 211_915_000_000.0
    assert fy_map[(2024, "FY")] == 245_122_000_000.0
    assert fy_map[(2025, "FY")] == 281_724_000_000.0
    assert fy_map[(2025, "Q3")] == 70_000_000_000.0

    assert provider.parse_companyfacts_json("MSFT", {"facts": None}, cache_record_id="c1") == []


def test_sec_edgar_resolve_cik_handles_null_entries() -> None:
    fake_http = _FakeHttpClient(
        {
            "company_tickers.json": {
                "0": {"ticker": None, "cik_str": 123, "title": "Bad"},
                "1": {"ticker": "BAD", "cik_str": None, "title": "Missing"},
                "2": {"ticker": "msft", "cik_str": 789019, "title": "MICROSOFT CORP"},
            }
        }
    )
    provider = SecEdgarProvider(
        user_agent="OfnirTest/0.1 test@example.com",
        http_client=fake_http,  # type: ignore[arg-type]
    )
    cik, title = provider.resolve_cik("MSFT")
    assert cik == "0000789019"
    assert title == "MICROSOFT CORP"
    assert provider.resolve_cik("msft") == ("0000789019", "MICROSOFT CORP")
    assert len(fake_http.requests) == 1


def test_tiingo_live_adapter_preserves_ohlc_and_handles_nulls() -> None:
    from ofnir.providers.tiingo import TiingoPriceProvider

    fake_http = _FakeHttpClient(
        [
            [
                {"date": None, "close": 100.0},
                {
                    "date": "2024-06-07T00:00:00.000Z",
                    "open": 1200.0,
                    "high": 1220.0,
                    "low": 1190.0,
                    "close": 1210.0,
                    "adjOpen": 120.0,
                    "adjHigh": 122.0,
                    "adjLow": 119.0,
                    "adjClose": 121.0,
                    "volume": 5_000_000,
                },
                {
                    "date": "2024-06-10T00:00:00.000Z",
                    "open": None,
                    "high": None,
                    "low": None,
                    "close": 122.0,
                    "adjClose": None,
                    "volume": None,
                },
            ]
        ]
    )
    provider = TiingoPriceProvider(
        api_key="demo-tiingo",
        http_client=fake_http,  # type: ignore[arg-type]
    )
    result = provider.fetch_prices("NVDA", start_date="2024-06-01")
    assert len(result.bars) == 2
    first_bar = result.bars[0]
    assert first_bar.low <= first_bar.close <= first_bar.high
    assert first_bar.close == 1210.0
    assert first_bar.adj_close == 121.0
    second_bar = result.bars[1]
    assert second_bar.open == 122.0
    assert second_bar.adj_close == 122.0
    assert second_bar.volume == 0
    assert fake_http.requests[0][1] == {"startDate": "2024-06-01"}


def test_finnhub_live_adapter_handles_null_fields() -> None:
    fake_http = _FakeHttpClient(
        {
            "/company-news": [
                {
                    "id": None,
                    "headline": None,
                    "summary": "Brief",
                    "source": None,
                    "url": None,
                    "datetime": True,
                }
            ],
            "/quote": {"c": None},
        }
    )
    provider = FinnhubNewsProvider(
        api_key="demo-finnhub",
        http_client=fake_http,  # type: ignore[arg-type]
    )
    news = provider.fetch_news("MSFT")
    assert len(news.items) == 1
    assert news.items[0].headline == ""
    assert news.items[0].source == "Finnhub"
    quote = provider.fetch_quote("MSFT")
    assert quote.quote is None
    assert quote.warning is not None


def test_fred_live_adapter_passes_alfred_params_and_skips_missing() -> None:
    from ofnir.providers.fred import FredMacroProvider

    fake_http = _FakeHttpClient(
        [
            {
                "observations": [
                    {"date": "2026-11-25", "value": ".", "realtime_start": "2026-11-27"},
                    {"date": "2026-11-26", "value": "4.25", "realtime_start": "2026-11-27"},
                ]
            }
        ]
    )
    provider = FredMacroProvider(
        api_key="demo-fred",
        http_client=fake_http,  # type: ignore[arg-type]
        realtime_start="2026-01-01",
        realtime_end="2026-11-27",
    )
    res = provider.fetch_macro(["DGS10"])
    assert len(res.observations) == 1
    assert res.observations[0].value == 4.25
    req_params = fake_http.requests[0][1]
    assert req_params is not None
    assert req_params["realtime_start"] == "2026-01-01"
    assert req_params["realtime_end"] == "2026-11-27"


def test_token_bucket_rate_limiter_refills_over_time() -> None:
    now = [100.0]
    limiter = TokenBucketRateLimiter(rate_per_sec=2.0, capacity=2.0, clock=lambda: now[0])
    assert limiter.try_acquire() is True
    assert limiter.try_acquire() is True
    assert limiter.try_acquire() is False
    now[0] += 0.5
    assert limiter.try_acquire() is True
    assert limiter.try_acquire() is False
