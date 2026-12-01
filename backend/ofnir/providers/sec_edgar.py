"""SEC EDGAR filings and XBRL companyfacts provider adapter."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from datetime import UTC, date, datetime
from typing import Any

import httpx

from ofnir.providers.protocols import FilingsFetchResult, FundamentalsFetchResult
from ofnir.providers.rate_limit import TokenBucketRateLimiter
from ofnir.storage.models import CacheRecord, FilingChunk, FinancialFact

SEC_COMPANY_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_COMPANYFACTS_URL_TEMPLATE = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"

US_GAAP_TAG_TO_METRIC: dict[str, tuple[str, str]] = {
    "Revenues": ("revenue", "USD"),
    "RevenueFromContractWithCustomerExcludingAssessedTax": ("revenue", "USD"),
    "SalesRevenueNet": ("revenue", "USD"),
    "OperatingIncomeLoss": ("operating_income", "USD"),
    "NetIncomeLoss": ("net_income", "USD"),
    "NetCashProvidedByUsedInOperatingActivities": ("operating_cash_flow", "USD"),
    "PaymentsToAcquirePropertyPlantAndEquipment": ("capex", "USD"),
    "ShareBasedCompensation": ("stock_based_comp", "USD"),
    "InterestExpense": ("interest_expense", "USD"),
    "InterestExpenseDebt": ("interest_expense", "USD"),
    "DepreciationDepletionAndAmortization": ("depreciation_amortization", "USD"),
    "DepreciationAndAmortization": ("depreciation_amortization", "USD"),
    "LongTermDebtAndCapitalLeaseObligations": ("total_debt", "USD"),
    "LongTermDebt": ("total_debt", "USD"),
    "CashAndCashEquivalentsAtCarryingValue": ("cash_and_equivalents", "USD"),
    "CashCashEquivalentsAndShortTermInvestments": ("cash_and_equivalents", "USD"),
    "StockholdersEquity": ("shareholders_equity", "USD"),
    "WeightedAverageNumberOfDilutedSharesOutstanding": ("shares_diluted", "shares"),
    "CommonStockSharesOutstanding": ("shares_diluted", "shares"),
}

ALLOWED_FORMS = {"10-K", "10-K/A", "10-Q", "10-Q/A"}
ALLOWED_PERIODS = {"FY", "Q1", "Q2", "Q3", "Q4"}

_SECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Item 1A. Risk Factors", re.compile(r"item\s+1a\.?\s*[-\u2014:.]?\s*risk\s+factors", re.I)),
    (
        "Item 7. MD&A",
        re.compile(r"item\s+7\.?\s*[-\u2014:.]?\s*management[\u2019']?s\s+discussion", re.I),
    ),
    (
        "Item 8. Financial Statements & Footnotes",
        re.compile(r"item\s+8\.?\s*[-\u2014:.]?\s*financial\s+statements", re.I),
    ),
]


def _clean_str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    cleaned = str(value).strip()
    return cleaned if cleaned else default


def _parse_iso_date(value: Any) -> date | None:
    if not isinstance(value, str) or len(value.strip()) < 10:
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def _duration_matches_period(fiscal_period: str, start_val: Any, end_val: Any) -> bool:
    start_dt = _parse_iso_date(start_val)
    end_dt = _parse_iso_date(end_val)
    if start_dt is None or end_dt is None:
        return True
    days = (end_dt - start_dt).days
    if days < 0:
        return False
    if fiscal_period == "FY":
        return 300 <= days <= 400
    return 60 <= days <= 120


def _chunk_text(text: str, max_chars: int = 2400) -> list[str]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(start + max_chars, len(cleaned))
        chunks.append(cleaned[start:end].strip())
        start = end
    return chunks


def _extract_10k_sections(latest: Any, fallback_text: str) -> list[tuple[str, str]]:
    """Extract key 10-K sections (Item 1A, 7, 8) via edgartools object or regex scan."""
    sections: list[tuple[str, str]] = []
    obj_method = getattr(latest, "obj", None)
    if callable(obj_method):
        try:
            tenk = obj_method()
        except Exception:
            tenk = None
        if tenk is not None:
            attr_map = [
                ("Item 1A. Risk Factors", "risk_factors"),
                ("Item 7. MD&A", "management_discussion"),
                ("Item 8. Financial Statements & Footnotes", "financials"),
            ]
            for title, attr_name in attr_map:
                raw_sec = getattr(tenk, attr_name, None)
                if raw_sec is not None:
                    text_val = _clean_str(raw_sec)
                    if len(text_val) >= 40:
                        sections.append((title, text_val[:12000]))

    if sections:
        return sections

    if fallback_text:
        for title, pattern in _SECTION_PATTERNS:
            matches = list(pattern.finditer(fallback_text))
            if not matches:
                continue
            # Prefer the last match to skip table-of-contents entries near the front.
            start_idx = matches[-1].start()
            excerpt = fallback_text[start_idx : start_idx + 9600].strip()
            if excerpt:
                sections.append((title, excerpt))

    if not sections and fallback_text:
        sections.append(("10-K Filing Excerpt", fallback_text[:24000]))
    return sections


class SecEdgarProvider:
    """Adapter for SEC EDGAR filings (edgartools) and XBRL companyfacts JSON."""

    provider_name = "sec_edgar"

    def __init__(
        self,
        user_agent: str,
        rate_limiter: TokenBucketRateLimiter | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        cleaned_agent = user_agent.strip()
        if not cleaned_agent:
            raise ValueError("OFNIR_SEC_USER_AGENT must be configured for SEC EDGAR requests")
        self.user_agent = cleaned_agent
        self.rate_limiter = rate_limiter or TokenBucketRateLimiter(rate_per_sec=8.0, capacity=8.0)
        self._http_client = http_client
        self._cik_cache: dict[str, tuple[str, str]] = {}
        self._cik_lock = threading.Lock()

    def _get_json(self, url: str) -> dict[str, Any]:
        self.rate_limiter.acquire()
        headers = {"User-Agent": self.user_agent, "Accept": "application/json"}
        if self._http_client is not None:
            response = self._http_client.get(url, headers=headers, timeout=30.0)
            response.raise_for_status()
            data = response.json()
        else:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(url, headers=headers)
                response.raise_for_status()
                data = response.json()
        if not isinstance(data, dict):
            raise ValueError(f"Unexpected non-object JSON response from SEC EDGAR: {url}")
        return data

    def resolve_cik(self, ticker: str) -> tuple[str, str]:
        """Resolve zero-padded 10-digit CIK and entity title for a U.S. ticker."""
        normalized = ticker.strip().upper()
        with self._cik_lock:
            if normalized in self._cik_cache:
                return self._cik_cache[normalized]

        payload = self._get_json(SEC_COMPANY_TICKERS_URL)
        parsed: dict[str, tuple[str, str]] = {}
        for entry in payload.values():
            if not isinstance(entry, dict):
                continue
            raw_ticker = entry.get("ticker")
            raw_cik = entry.get("cik_str")
            if not isinstance(raw_ticker, str) or not raw_ticker.strip():
                continue
            if raw_cik is None or isinstance(raw_cik, bool):
                continue
            try:
                cik_int = int(raw_cik)
            except (TypeError, ValueError):
                continue
            entry_ticker = raw_ticker.strip().upper()
            title = _clean_str(entry.get("title"), default=entry_ticker)
            parsed[entry_ticker] = (f"{cik_int:010d}", title)

        with self._cik_lock:
            self._cik_cache.update(parsed)
            if normalized not in self._cik_cache:
                raise ValueError(f"Ticker '{normalized}' not found in SEC company_tickers.json")
            return self._cik_cache[normalized]

    def build_cache_record(
        self,
        ticker: str,
        record_type: str,
        as_of_date: str,
        filed_at: str | None,
        endpoint_or_accession: str,
        raw_json: dict[str, Any] | list[Any] | None = None,
        summary_text: str = "",
        ttl_seconds: int = 86400,
    ) -> CacheRecord:
        """Build an append-only CacheRecord with deterministic SHA-256 content hash."""
        payload: dict[str, Any] | list[Any] = {} if raw_json is None else raw_json
        serialized = json.dumps(payload, sort_keys=True)
        content_hash = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        return CacheRecord(
            ticker=ticker,
            provider=self.provider_name,
            record_type=record_type,
            endpoint_or_accession=endpoint_or_accession,
            as_of_date=as_of_date,
            filed_at=filed_at,
            retrieved_at=datetime.now(UTC),
            ttl_seconds=ttl_seconds,
            content_hash=content_hash,
            raw_json=payload,
            summary_text=summary_text,
        )

    def parse_companyfacts_json(
        self,
        ticker: str,
        payload: dict[str, Any],
        cache_record_id: str,
    ) -> list[FinancialFact]:
        """Parse SEC XBRL companyfacts JSON preserving point-in-time filed_at & periods."""
        normalized_ticker = ticker.strip().upper()
        facts_root = payload.get("facts")
        if not isinstance(facts_root, dict):
            return []
        us_gaap = facts_root.get("us-gaap")
        if not isinstance(us_gaap, dict):
            return []

        # Keep earliest matching tag priority per (metric, resolved_fy, fp, filed, accn).
        chosen: dict[tuple[str, int, str, str, str], FinancialFact] = {}

        for tag, (metric, preferred_unit) in US_GAAP_TAG_TO_METRIC.items():
            tag_data = us_gaap.get(tag)
            if not isinstance(tag_data, dict):
                continue
            units = tag_data.get("units")
            if not isinstance(units, dict):
                continue
            entries = units.get(preferred_unit)
            if not isinstance(entries, list):
                continue

            # Group valid entries by filing (fy, fp, filed, accn) so comparative multi-year
            # rows emitted by one 10-K resolve to their true fiscal year instead of colliding.
            grouped: dict[tuple[int, str, str, str], list[tuple[date, str, float]]] = {}
            for item in entries:
                if not isinstance(item, dict):
                    continue
                form = _clean_str(item.get("form")).upper()
                fiscal_period = _clean_str(item.get("fp")).upper()
                if form not in ALLOWED_FORMS or fiscal_period not in ALLOWED_PERIODS:
                    continue
                fy = item.get("fy")
                period_end = item.get("end")
                filed_at = item.get("filed")
                accession_no = item.get("accn")
                val = item.get("val")
                if (
                    not isinstance(fy, int)
                    or isinstance(fy, bool)
                    or not isinstance(period_end, str)
                    or not isinstance(filed_at, str)
                    or not isinstance(accession_no, str)
                    or not isinstance(val, (int, float))
                    or isinstance(val, bool)
                ):
                    continue
                end_dt = _parse_iso_date(period_end)
                if end_dt is None:
                    continue
                if not _duration_matches_period(fiscal_period, item.get("start"), period_end):
                    continue

                group_key = (fy, fiscal_period, filed_at.strip(), accession_no.strip())
                grouped.setdefault(group_key, []).append((end_dt, period_end.strip(), float(val)))

            for (filing_fy, fiscal_period, filed_at, accession_no), rows in grouped.items():
                latest_end_year = max(row[0].year for row in rows)
                # Sort newest period_end first so comparative periods resolve accurately.
                rows_by_end = sorted(rows, key=lambda r: r[0], reverse=True)
                for end_dt, period_end, numeric_val in rows_by_end:
                    resolved_fy = filing_fy - (latest_end_year - end_dt.year)
                    natural_key = (metric, resolved_fy, fiscal_period, filed_at, accession_no)
                    if natural_key in chosen:
                        continue
                    chosen[natural_key] = FinancialFact(
                        ticker=normalized_ticker,
                        metric=metric,
                        fiscal_year=resolved_fy,
                        fiscal_period=fiscal_period,
                        period_end=period_end,
                        filed_at=filed_at,
                        accession_no=accession_no,
                        value=numeric_val,
                        unit=preferred_unit,
                        cache_record_id=cache_record_id,
                    )

        facts = list(chosen.values())
        facts.sort(key=lambda f: (f.fiscal_year, f.fiscal_period, f.filed_at, f.metric))
        return facts

    def fetch_fundamentals(self, ticker: str) -> FundamentalsFetchResult:
        """Fetch SEC XBRL companyfacts JSON for a ticker."""
        normalized = ticker.strip().upper()
        cik, entity_name = self.resolve_cik(normalized)
        url = SEC_COMPANYFACTS_URL_TEMPLATE.format(cik=cik)
        payload = self._get_json(url)
        facts = self.parse_companyfacts_json(normalized, payload, cache_record_id="")
        latest_filed = max((fact.filed_at for fact in facts), default=None)
        latest_period = max(
            (fact.period_end for fact in facts),
            default=datetime.now(UTC).date().isoformat(),
        )
        resolved_name = _clean_str(payload.get("entityName"), default=entity_name)
        return FundamentalsFetchResult(
            as_of_date=latest_period,
            filed_at=latest_filed,
            endpoint_or_accession=f"companyfacts/CIK{cik}.json",
            raw_json={
                "cik": cik,
                "entityName": resolved_name,
                "fact_count": len(facts),
            },
            summary_text=f"SEC XBRL companyfacts for {normalized} ({len(facts)} normalized facts)",
            facts=facts,
        )

    def fetch_filings(self, ticker: str) -> FilingsFetchResult:
        """Fetch latest 10-K filing sections via edgartools with rate limiting."""
        from edgar.entity.core import Company
        from edgar.settings import set_identity

        normalized = ticker.strip().upper()
        self.rate_limiter.acquire()
        set_identity(self.user_agent)
        company = Company(normalized)
        filings = company.get_filings(form="10-K")
        latest_raw: Any = filings.latest(1) if filings is not None else None
        if isinstance(latest_raw, list):
            latest: Any = latest_raw[0] if latest_raw else None
        else:
            latest = latest_raw
        if latest is None:
            raise ValueError(f"No 10-K filings found on SEC EDGAR for '{normalized}'")

        today_iso = datetime.now(UTC).date().isoformat()
        filed_at = _clean_str(getattr(latest, "filing_date", None), default=today_iso)
        period_of_report = _clean_str(getattr(latest, "report_date", None), default=filed_at)
        accession = _clean_str(getattr(latest, "accession_no", None))
        company_name = _clean_str(getattr(company, "name", None), default=normalized)
        cik_raw = getattr(company, "cik", None)
        cik_str = _clean_str(cik_raw)
        cik = f"{int(cik_str):010d}" if cik_str.isdigit() else cik_str

        self.rate_limiter.acquire()
        text_method = getattr(latest, "text", None)
        filing_text = _clean_str(text_method()) if callable(text_method) else ""
        extracted_sections = _extract_10k_sections(latest, filing_text)

        chunks: list[FilingChunk] = []
        chunk_idx = 0
        for section_title, section_body in extracted_sections:
            for segment in _chunk_text(section_body, max_chars=2400)[:4]:
                chunks.append(
                    FilingChunk(
                        cache_record_id="",
                        ticker=normalized,
                        form_type="10-K",
                        section_title=section_title,
                        filed_at=filed_at,
                        chunk_index=chunk_idx,
                        content=segment,
                    )
                )
                chunk_idx += 1

        return FilingsFetchResult(
            as_of_date=period_of_report,
            filed_at=filed_at,
            endpoint_or_accession=accession,
            raw_json={
                "ticker": normalized,
                "company_name": company_name,
                "cik": cik,
                "form": "10-K",
                "accession_no": accession,
                "filed_at": filed_at,
                "chunk_count": len(chunks),
            },
            summary_text=f"SEC 10-K filing {accession} filed {filed_at} ({len(chunks)} chunks)",
            company_name=company_name,
            cik=cik,
            chunks=chunks,
        )
