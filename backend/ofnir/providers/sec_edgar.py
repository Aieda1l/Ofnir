"""SEC EDGAR multi-form filings, submissions catalog, and XBRL companyfacts adapter."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from datetime import UTC, date, datetime
from typing import Any

import httpx

from ofnir.providers.http_client import fetch_json_with_retry
from ofnir.providers.protocols import FilingsFetchResult, FundamentalsFetchResult
from ofnir.providers.rate_limit import TokenBucketRateLimiter
from ofnir.storage.models import (
    BusinessModelType,
    CacheRecord,
    FilingChunk,
    FilingMetadata,
    FinancialFact,
    InsiderTransaction,
)

SEC_COMPANY_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL_TEMPLATE = "https://data.sec.gov/submissions/CIK{cik}.json"
SEC_COMPANYFACTS_URL_TEMPLATE = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"

# Canonical financial concepts separated cleanly so economically distinct items
# (e.g. long-term debt vs total debt, pure cash vs cash+STI, diluted vs ending shares)
# are never silently conflated.
US_GAAP_TAG_TO_METRIC: dict[str, tuple[str, str]] = {
    # Income statement (duration)
    "RevenueFromContractWithCustomerExcludingAssessedTax": ("revenue", "USD"),
    "Revenues": ("revenue", "USD"),
    "SalesRevenueNet": ("revenue", "USD"),
    "InterestAndDividendIncomeOperating": ("revenue", "USD"),
    "CostOfGoodsAndServicesSold": ("cost_of_revenue", "USD"),
    "CostOfRevenue": ("cost_of_revenue", "USD"),
    "GrossProfit": ("gross_profit", "USD"),
    "ResearchAndDevelopmentExpense": ("rd_expense", "USD"),
    "SellingGeneralAndAdministrativeExpense": ("sga_expense", "USD"),
    "OperatingIncomeLoss": ("operating_income", "USD"),
    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest": (
        "pretax_income",
        "USD",
    ),
    "IncomeTaxExpenseBenefit": ("income_tax_expense", "USD"),
    "NetIncomeLoss": ("net_income", "USD"),
    "InterestExpense": ("interest_expense", "USD"),
    "InterestExpenseDebt": ("interest_expense", "USD"),
    # Cash flow statement (duration; often reported cumulative YTD in 10-Q)
    "NetCashProvidedByUsedInOperatingActivities": ("operating_cash_flow", "USD"),
    "PaymentsToAcquirePropertyPlantAndEquipment": ("capex", "USD"),
    "PaymentsToAcquireProductiveAssets": ("capex", "USD"),
    "ShareBasedCompensation": ("stock_based_comp", "USD"),
    "DepreciationDepletionAndAmortization": ("depreciation_amortization", "USD"),
    "DepreciationAndAmortization": ("depreciation_amortization", "USD"),
    "PaymentsOfDividends": ("dividends_paid", "USD"),
    "PaymentsOfDividendsCommonStock": ("dividends_paid", "USD"),
    "PaymentsForRepurchaseOfCommonStock": ("share_repurchases", "USD"),
    "PaymentsToAcquireBusinessesNetOfCashAcquired": ("acquisitions", "USD"),
    # Balance sheet (instant)
    "CashAndCashEquivalentsAtCarryingValue": ("cash_and_equivalents", "USD"),
    "MarketableSecuritiesCurrent": ("short_term_investments", "USD"),
    "ShortTermInvestments": ("short_term_investments", "USD"),
    "AvailableForSaleSecuritiesDebtSecuritiesCurrent": ("short_term_investments", "USD"),
    "CashCashEquivalentsAndShortTermInvestments": ("cash_and_short_term_investments", "USD"),
    "AccountsReceivableNetCurrent": ("accounts_receivable", "USD"),
    "InventoryNet": ("inventory", "USD"),
    "AssetsCurrent": ("current_assets", "USD"),
    "PropertyPlantAndEquipmentNet": ("property_plant_equipment", "USD"),
    "Goodwill": ("goodwill", "USD"),
    "IntangibleAssetsNetExcludingGoodwill": ("intangible_assets", "USD"),
    "Assets": ("total_assets", "USD"),
    "LiabilitiesCurrent": ("current_liabilities", "USD"),
    "Liabilities": ("total_liabilities", "USD"),
    "LongTermDebtCurrent": ("short_term_debt", "USD"),
    "ShortTermBorrowings": ("short_term_debt", "USD"),
    "DebtCurrent": ("short_term_debt", "USD"),
    "CommercialPaper": ("short_term_debt", "USD"),
    "LongTermDebtNoncurrent": ("long_term_debt", "USD"),
    "LongTermDebt": ("long_term_debt", "USD"),
    "OperatingLeaseLiability": ("lease_liabilities", "USD"),
    "FinanceLeaseLiability": ("lease_liabilities", "USD"),
    "DebtAndCapitalLeaseObligations": ("total_debt", "USD"),
    "LongTermDebtAndCapitalLeaseObligations": ("total_debt", "USD"),
    "RetainedEarningsAccumulatedDeficit": ("retained_earnings", "USD"),
    "StockholdersEquity": ("shareholders_equity", "USD"),
    "MinorityInterest": ("minority_interest", "USD"),
    "PreferredStockValue": ("preferred_stock", "USD"),
    # Share counts (kept distinct: diluted weighted-average vs basic vs ending common)
    "WeightedAverageNumberOfDilutedSharesOutstanding": ("shares_diluted", "shares"),
    "WeightedAverageNumberOfSharesOutstandingBasic": ("shares_basic", "shares"),
    "CommonStockSharesOutstanding": ("common_shares_outstanding", "shares"),
}

DEI_TAG_TO_METRIC: dict[str, tuple[str, str]] = {
    "EntityCommonStockSharesOutstanding": ("common_shares_outstanding", "shares"),
}

DURATION_METRICS: set[str] = {
    "revenue",
    "cost_of_revenue",
    "gross_profit",
    "rd_expense",
    "sga_expense",
    "operating_income",
    "pretax_income",
    "income_tax_expense",
    "net_income",
    "interest_expense",
    "operating_cash_flow",
    "capex",
    "stock_based_comp",
    "depreciation_amortization",
    "dividends_paid",
    "share_repurchases",
    "acquisitions",
    "shares_diluted",
    "shares_basic",
}

INSTANT_METRICS: set[str] = {
    "cash_and_equivalents",
    "short_term_investments",
    "cash_and_short_term_investments",
    "accounts_receivable",
    "inventory",
    "current_assets",
    "property_plant_equipment",
    "goodwill",
    "intangible_assets",
    "total_assets",
    "current_liabilities",
    "total_liabilities",
    "short_term_debt",
    "long_term_debt",
    "lease_liabilities",
    "total_debt",
    "retained_earnings",
    "shareholders_equity",
    "minority_interest",
    "preferred_stock",
    "common_shares_outstanding",
}

# Flow metrics that are additive across cumulative YTD quarters (shares are averages, not sums).
CUMULATIVE_ADDITIVE_METRICS: set[str] = {
    "revenue",
    "cost_of_revenue",
    "gross_profit",
    "rd_expense",
    "sga_expense",
    "operating_income",
    "pretax_income",
    "income_tax_expense",
    "net_income",
    "interest_expense",
    "operating_cash_flow",
    "capex",
    "stock_based_comp",
    "depreciation_amortization",
    "dividends_paid",
    "share_repurchases",
    "acquisitions",
}

ALLOWED_XBRL_FORMS = {"10-K", "10-K/A", "10-Q", "10-Q/A", "20-F", "20-F/A", "6-K"}
ALLOWED_PERIODS = {"FY", "Q1", "Q2", "Q3", "Q4"}

RELEVANT_CATALOG_FORMS: set[str] = {
    "10-K",
    "10-K/A",
    "10-Q",
    "10-Q/A",
    "8-K",
    "8-K/A",
    "4",
    "4/A",
    "DEF 14A",
    "SC 13D",
    "SC 13D/A",
    "SC 13G",
    "SC 13G/A",
    "13F-HR",
    "13F-HR/A",
    "20-F",
    "20-F/A",
    "6-K",
}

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
    (
        "Item 2. MD&A (10-Q)",
        re.compile(r"item\s+2\.?\s*[-\u2014:.]?\s*management[\u2019']?s\s+discussion", re.I),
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


def classify_sic_to_sector_and_model(sic: str | int | None) -> tuple[str, BusinessModelType]:
    """Map a 4-digit SEC SIC code to canonical sector and business model."""
    if sic is None:
        return "Unknown", "operating"
    try:
        code = int(str(sic).strip())
    except ValueError:
        return "Unknown", "operating"

    if 6000 <= code <= 6299:
        return "Financials", "bank"
    if 6300 <= code <= 6499:
        return "Financials", "insurance"
    if code == 6798 or 6500 <= code <= 6599:
        return "Real Estate", "reit"
    if 6700 <= code <= 6799:
        return "Financials", "operating"
    if 4900 <= code <= 4999:
        return "Utilities", "utility"
    if 1000 <= code <= 1499 or 2900 <= code <= 2999:
        return "Energy & Materials", "commodity"
    if code in {2833, 2834, 2835, 2836}:
        return "Healthcare", "biopharma"
    if code in {7370, 7371, 7372, 7373, 7374}:
        return "Technology", "software"
    if 3570 <= code <= 3699 or 3810 <= code <= 3849:
        return "Technology", "operating"
    if 5200 <= code <= 5999:
        return "Consumer Discretionary", "operating"
    if 2000 <= code <= 2199 or 5140 <= code <= 5149:
        return "Consumer Staples", "operating"
    if 3840 <= code <= 3859 or 8000 <= code <= 8099:
        return "Healthcare", "operating"
    if 2000 <= code <= 3999 or 4000 <= code <= 4799:
        return "Industrials", "operating"
    if 4800 <= code <= 4899:
        return "Communication Services", "operating"
    return "Industrials", "operating"


def _classify_duration_bucket(days: int) -> str | None:
    """Classify a duration span in days (supporting 52/53-week fiscal calendars)."""
    if 60 <= days <= 120:
        return "Q"
    if 150 <= days <= 215:
        return "YTD6"
    if 240 <= days <= 305:
        return "YTD9"
    if 330 <= days <= 395:
        return "FY"
    return None


def _resolve_fiscal_year(end_dt: date, latest_end_dt: date, filing_fy: int) -> int:
    """Resolve true fiscal year for comparative rows including 52/53-week Jan rollovers."""
    delta_days = (latest_end_dt - end_dt).days
    year_offset = round(delta_days / 365.25)
    return filing_fy - year_offset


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


def _extract_filing_sections(
    filing_obj: Any, form_type: str, fallback_text: str
) -> list[tuple[str, str]]:
    """Extract key sections from 10-K, 10-Q, or 8-K via edgartools or regex fallback."""
    sections: list[tuple[str, str]] = []
    obj_method = getattr(filing_obj, "obj", None)
    if callable(obj_method):
        try:
            parsed_obj = obj_method()
        except Exception:
            parsed_obj = None
        if parsed_obj is not None:
            attr_map = [
                ("Item 1A. Risk Factors", "risk_factors"),
                ("Item 7. MD&A", "management_discussion"),
                ("Item 8. Financial Statements & Footnotes", "financials"),
            ]
            for title, attr_name in attr_map:
                raw_sec = getattr(parsed_obj, attr_name, None)
                if raw_sec is not None:
                    text_val = _clean_str(raw_sec)
                    if len(text_val) >= 40:
                        sections.append((title, text_val[:14400]))

    if sections:
        return sections

    if fallback_text:
        for title, pattern in _SECTION_PATTERNS:
            matches = list(pattern.finditer(fallback_text))
            if not matches:
                continue
            start_idx = matches[-1].start()
            excerpt = fallback_text[start_idx : start_idx + 12000].strip()
            if excerpt:
                sections.append((title, excerpt))

    if not sections and fallback_text:
        sections.append((f"{form_type} Filing Excerpt", fallback_text[:24000]))
    return sections


def parse_form4_xml(
    ticker: str,
    accession_no: str,
    filed_at: str,
    xml_text: str,
    cache_record_id: str = "",
) -> list[InsiderTransaction]:
    """Parse SEC Form 4 ownership XML into normalized InsiderTransaction records."""
    import xml.etree.ElementTree as ET

    normalized_ticker = ticker.strip().upper()
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    def _text(node: ET.Element | None, path: str) -> str:
        if node is None:
            return ""
        found = node.find(path)
        return found.text.strip() if found is not None and found.text else ""

    def _bool_flag(node: ET.Element | None, path: str) -> bool:
        val = _text(node, path).lower()
        return val in {"1", "true", "y"}

    def _opt_float(node: ET.Element | None, path: str) -> float | None:
        raw = _text(node, path)
        if not raw:
            return None
        try:
            return float(raw)
        except ValueError:
            return None

    owner_node = root.find("reportingOwner")
    insider_name = _text(owner_node, "reportingOwnerId/rptOwnerName") or "Unknown Insider"
    rel_node = owner_node.find("reportingOwnerRelationship") if owner_node is not None else None
    insider_title = _text(rel_node, "officerTitle")
    is_officer = _bool_flag(rel_node, "isOfficer")
    is_director = _bool_flag(rel_node, "isDirector")
    is_ten_pct = _bool_flag(rel_node, "isTenPercentOwner")

    transactions: list[InsiderTransaction] = []
    for txn in root.findall(".//nonDerivativeTable/nonDerivativeTransaction"):
        txn_date = _text(txn, "transactionDate/value") or filed_at
        code = _text(txn, "transactionCoding/transactionCode").upper()
        shares = _opt_float(txn, "transactionAmounts/transactionShares/value")
        if not code or shares is None:
            continue
        acquired_disposed = _text(
            txn, "transactionAmounts/transactionAcquiredDisposedCode/value"
        ).upper()
        signed_shares = -abs(shares) if acquired_disposed == "D" else abs(shares)
        price = _opt_float(txn, "transactionAmounts/transactionPricePerShare/value")
        after = _opt_float(txn, "postTransactionAmounts/sharesOwnedFollowingTransaction/value")
        ownership_nature = _text(txn, "ownershipNature/directOrIndirectOwnership/value").upper()
        transactions.append(
            InsiderTransaction(
                ticker=normalized_ticker,
                accession_no=accession_no,
                filed_at=filed_at,
                transaction_date=txn_date,
                insider_name=insider_name,
                insider_title=insider_title,
                is_officer=is_officer,
                is_director=is_director,
                is_ten_percent_owner=is_ten_pct,
                transaction_code=code,
                shares=signed_shares,
                price_per_share=price,
                shares_owned_after=after,
                is_direct=(ownership_nature != "I"),
                cache_record_id=cache_record_id,
            )
        )
    return transactions


def run_accounting_reconciliation(facts: list[FinancialFact]) -> list[str]:
    """Run deterministic accounting identity checks and return explicit discrepancy warnings."""
    warnings: list[str] = []
    latest_by_period: dict[tuple[int, str], dict[str, FinancialFact]] = {}
    ordered = sorted(
        facts, key=lambda f: (f.fiscal_year, f.fiscal_period, f.filed_at, f.accession_no)
    )
    for fact in ordered:
        latest_by_period.setdefault((fact.fiscal_year, fact.fiscal_period), {})[fact.metric] = fact

    for (fy, fp), metrics in sorted(latest_by_period.items()):
        label = f"FY{fy} {fp}"
        if "revenue" in metrics and metrics["revenue"].value < 0:
            warnings.append(f"{label}: negative revenue ({metrics['revenue'].value:,.0f})")
        if "shares_diluted" in metrics and metrics["shares_diluted"].value <= 0:
            warnings.append(f"{label}: non-positive diluted shares")

        assets = metrics.get("total_assets")
        liab = metrics.get("total_liabilities")
        equity = metrics.get("shareholders_equity")
        if assets is not None and liab is not None and equity is not None and assets.value > 0:
            minority = metrics["minority_interest"].value if "minority_interest" in metrics else 0.0
            rhs = liab.value + equity.value + minority
            diff_pct = abs(assets.value - rhs) / abs(assets.value)
            if diff_pct > 0.03:
                warnings.append(
                    f"{label}: balance sheet mismatch (Assets={assets.value:,.0f} vs "
                    f"L+E={rhs:,.0f}, diff={diff_pct:.1%})"
                )

        rev = metrics.get("revenue")
        cogs = metrics.get("cost_of_revenue")
        gp = metrics.get("gross_profit")
        if rev is not None and cogs is not None and gp is not None and not gp.is_derived:
            expected_gp = rev.value - cogs.value
            denom = max(abs(rev.value), 1.0)
            if abs(gp.value - expected_gp) / denom > 0.03:
                warnings.append(
                    f"{label}: gross profit reconciliation diff "
                    f"(reported={gp.value:,.0f} vs rev-cogs={expected_gp:,.0f})"
                )

        total_debt = metrics.get("total_debt")
        lt_debt = metrics.get("long_term_debt")
        if (
            total_debt is not None
            and lt_debt is not None
            and total_debt.value < lt_debt.value * 0.98
        ):
            warnings.append(
                f"{label}: total_debt ({total_debt.value:,.0f}) < "
                f"long_term_debt ({lt_debt.value:,.0f})"
            )

        cash = metrics.get("cash_and_equivalents")
        cash_sti = metrics.get("cash_and_short_term_investments")
        if cash is not None and cash_sti is not None and cash_sti.value < cash.value * 0.98:
            warnings.append(
                f"{label}: cash_and_short_term_investments ({cash_sti.value:,.0f}) < "
                f"cash_and_equivalents ({cash.value:,.0f})"
            )
    return warnings


class SecEdgarProvider:
    """Adapter for SEC EDGAR multi-form filings, submissions catalog, and XBRL companyfacts."""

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
        headers = {"User-Agent": self.user_agent, "Accept": "application/json"}
        data = fetch_json_with_retry(
            url,
            headers=headers,
            rate_limiters=[self.rate_limiter],
            http_client=self._http_client,
        )
        if not isinstance(data, dict):
            raise ValueError(f"Unexpected non-object JSON response from SEC EDGAR: {url}")
        return data

    def fetch_company_universe(self) -> list[tuple[str, str, str]]:
        """Fetch full SEC company_tickers.json universe as (ticker, cik, entity_name)."""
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
        return sorted((t, cik, title) for t, (cik, title) in parsed.items())

    def resolve_cik(self, ticker: str) -> tuple[str, str]:
        """Resolve zero-padded 10-digit CIK and entity title for a U.S. ticker."""
        normalized = ticker.strip().upper()
        with self._cik_lock:
            if normalized in self._cik_cache:
                return self._cik_cache[normalized]

        self.fetch_company_universe()
        with self._cik_lock:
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

    def parse_submissions_json(
        self,
        ticker: str,
        payload: dict[str, Any],
        cache_record_id: str = "",
        max_filings: int = 120,
    ) -> tuple[str, str, str, BusinessModelType, str | None, list[FilingMetadata]]:
        """Parse SEC submissions JSON into entity metadata and multi-form FilingMetadata list."""
        normalized_ticker = ticker.strip().upper()
        company_name = _clean_str(payload.get("name"), default=normalized_ticker)
        sic = _clean_str(payload.get("sic"))
        sic_desc = _clean_str(payload.get("sicDescription"), default="Unknown")
        sector, business_model = classify_sic_to_sector_and_model(sic)
        fye = _clean_str(payload.get("fiscalYearEnd")) or None
        cik_raw = _clean_str(payload.get("cik"))
        cik = f"{int(cik_raw):010d}" if cik_raw.isdigit() else cik_raw

        recent = (
            payload.get("filings", {}).get("recent", {})
            if isinstance(payload.get("filings"), dict)
            else {}
        )
        if not isinstance(recent, dict):
            return company_name, sector, sic_desc, business_model, fye, []

        accessions = recent.get("accessionNumber", [])
        forms = recent.get("form", [])
        filing_dates = recent.get("filingDate", [])
        acceptance_dts = recent.get("acceptanceDateTime", [])
        report_dates = recent.get("reportDate", [])
        primary_docs = recent.get("primaryDocument", [])
        items_list = recent.get("items", [])
        descriptions = recent.get("primaryDocDescription", [])

        count = min(len(accessions), len(forms), len(filing_dates))
        filings: list[FilingMetadata] = []
        for idx in range(count):
            form_type = _clean_str(forms[idx]).upper()
            if form_type not in RELEVANT_CATALOG_FORMS:
                continue
            accn = _clean_str(accessions[idx])
            filed_at = _clean_str(filing_dates[idx])
            if not accn or not filed_at:
                continue
            raw_items = items_list[idx] if idx < len(items_list) else []
            if isinstance(raw_items, str):
                parsed_items = [item.strip() for item in raw_items.split(",") if item.strip()]
            elif isinstance(raw_items, list):
                parsed_items = [_clean_str(item) for item in raw_items if _clean_str(item)]
            else:
                parsed_items = []
            accepted = _clean_str(acceptance_dts[idx]) if idx < len(acceptance_dts) else ""
            report_dt = _clean_str(report_dates[idx]) if idx < len(report_dates) else ""
            primary_doc = _clean_str(primary_docs[idx]) if idx < len(primary_docs) else ""
            desc = _clean_str(descriptions[idx]) if idx < len(descriptions) else ""
            filings.append(
                FilingMetadata(
                    accession_no=accn,
                    ticker=normalized_ticker,
                    cik=cik,
                    form_type=form_type,
                    filed_at=filed_at,
                    accepted_at=accepted or None,
                    report_date=report_dt or None,
                    primary_document=primary_doc,
                    is_amendment=form_type.endswith("/A"),
                    items=parsed_items,
                    description=desc,
                    cache_record_id=cache_record_id,
                )
            )
            if len(filings) >= max_filings:
                break
        return company_name, sector, sic_desc, business_model, fye, filings

    def parse_companyfacts_json(
        self,
        ticker: str,
        payload: dict[str, Any],
        cache_record_id: str,
    ) -> list[FinancialFact]:
        """Parse SEC XBRL companyfacts with PIT dates and YTD->Q2/Q3/Q4 reconstruction."""
        normalized_ticker = ticker.strip().upper()
        facts_root = payload.get("facts")
        if not isinstance(facts_root, dict):
            return []

        taxonomies: list[tuple[dict[str, Any], dict[str, tuple[str, str]]]] = []
        us_gaap = facts_root.get("us-gaap")
        if isinstance(us_gaap, dict):
            taxonomies.append((us_gaap, US_GAAP_TAG_TO_METRIC))
        dei = facts_root.get("dei")
        if isinstance(dei, dict):
            taxonomies.append((dei, DEI_TAG_TO_METRIC))
        if not taxonomies:
            return []

        chosen: dict[tuple[str, int, str, str, str], FinancialFact] = {}
        ytd_store: dict[tuple[str, int, str], FinancialFact] = {}

        for taxonomy_map, tag_mapping in taxonomies:
            for tag, (metric, preferred_unit) in tag_mapping.items():
                tag_data = taxonomy_map.get(tag)
                if not isinstance(tag_data, dict):
                    continue
                units = tag_data.get("units")
                if not isinstance(units, dict):
                    continue
                resolved_unit = preferred_unit
                entries = units.get(preferred_unit)
                if not isinstance(entries, list) and preferred_unit == "USD":
                    for alt_unit, alt_entries in units.items():
                        if isinstance(alt_entries, list) and len(str(alt_unit)) == 3:
                            resolved_unit = str(alt_unit).upper()
                            entries = alt_entries
                            break
                if not isinstance(entries, list):
                    continue

                grouped: dict[
                    tuple[int, str, str, str],
                    list[tuple[date, str, str | None, int | None, str, float]],
                ] = {}
                for item in entries:
                    if not isinstance(item, dict):
                        continue
                    form = _clean_str(item.get("form")).upper()
                    fiscal_period = _clean_str(item.get("fp")).upper()
                    if form not in ALLOWED_XBRL_FORMS or fiscal_period not in ALLOWED_PERIODS:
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
                    raw_start = item.get("start")
                    start_dt = _parse_iso_date(raw_start)
                    start_str = start_dt.isoformat() if start_dt is not None else None
                    duration_days = (end_dt - start_dt).days if start_dt is not None else None
                    if duration_days is not None and duration_days < 0:
                        continue
                    group_key = (fy, fiscal_period, filed_at.strip(), accession_no.strip())
                    grouped.setdefault(group_key, []).append(
                        (end_dt, period_end.strip(), start_str, duration_days, form, float(val))
                    )

                for (filing_fy, fiscal_period, filed_at, accession_no), rows in grouped.items():
                    latest_end_dt = max(row[0] for row in rows)
                    rows_by_end = sorted(rows, key=lambda r: r[0], reverse=True)
                    for end_dt, period_end, start_str, dur_days, form, numeric_val in rows_by_end:
                        resolved_fy = _resolve_fiscal_year(end_dt, latest_end_dt, filing_fy)
                        currency = resolved_unit if resolved_unit != "shares" else "USD"

                        if metric in INSTANT_METRICS:
                            if dur_days is not None and dur_days > 10:
                                continue
                            natural_key = (
                                metric,
                                resolved_fy,
                                fiscal_period,
                                filed_at,
                                accession_no,
                            )
                            if natural_key not in chosen:
                                chosen[natural_key] = FinancialFact(
                                    ticker=normalized_ticker,
                                    metric=metric,
                                    fiscal_year=resolved_fy,
                                    fiscal_period=fiscal_period,
                                    period_end=period_end,
                                    filed_at=filed_at,
                                    accession_no=accession_no,
                                    value=numeric_val,
                                    unit=resolved_unit,
                                    cache_record_id=cache_record_id,
                                    period_start=start_str,
                                    duration_days=dur_days,
                                    form_type=form,
                                    xbrl_tag=tag,
                                    is_derived=False,
                                    currency=currency,
                                )
                            continue

                        bucket = (
                            _classify_duration_bucket(dur_days)
                            if dur_days is not None
                            else ("FY" if fiscal_period == "FY" else "Q")
                        )
                        if bucket is None:
                            continue

                        fact_obj = FinancialFact(
                            ticker=normalized_ticker,
                            metric=metric,
                            fiscal_year=resolved_fy,
                            fiscal_period=fiscal_period,
                            period_end=period_end,
                            filed_at=filed_at,
                            accession_no=accession_no,
                            value=numeric_val,
                            unit=resolved_unit,
                            cache_record_id=cache_record_id,
                            period_start=start_str,
                            duration_days=dur_days,
                            form_type=form,
                            xbrl_tag=tag,
                            is_derived=False,
                            currency=currency,
                        )

                        if fiscal_period == "FY" and bucket == "FY":
                            natural_key = (metric, resolved_fy, "FY", filed_at, accession_no)
                            if natural_key not in chosen:
                                chosen[natural_key] = fact_obj
                        elif fiscal_period in {"Q1", "Q2", "Q3", "Q4"} and bucket == "Q":
                            natural_key = (
                                metric,
                                resolved_fy,
                                fiscal_period,
                                filed_at,
                                accession_no,
                            )
                            if natural_key not in chosen:
                                chosen[natural_key] = fact_obj
                        elif metric in CUMULATIVE_ADDITIVE_METRICS and bucket in {"YTD6", "YTD9"}:
                            ytd_key = (metric, resolved_fy, bucket)
                            existing_ytd = ytd_store.get(ytd_key)
                            if existing_ytd is None or filed_at >= existing_ytd.filed_at:
                                ytd_store[ytd_key] = fact_obj

        self._reconstruct_quarterly_from_ytd(chosen, ytd_store, normalized_ticker, cache_record_id)
        self._derive_canonical_composites(chosen, normalized_ticker, cache_record_id)

        facts = list(chosen.values())
        facts.sort(key=lambda f: (f.fiscal_year, f.fiscal_period, f.filed_at, f.metric))
        return facts

    def _reconstruct_quarterly_from_ytd(
        self,
        chosen: dict[tuple[str, int, str, str, str], FinancialFact],
        ytd_store: dict[tuple[str, int, str], FinancialFact],
        ticker: str,
        cache_record_id: str,
    ) -> None:
        """Reconstruct missing standalone Q2/Q3/Q4 flow facts from cumulative YTD & FY facts."""
        latest_direct: dict[tuple[str, int, str], FinancialFact] = {}
        for fact in sorted(chosen.values(), key=lambda f: (f.filed_at, f.accession_no)):
            latest_direct[(fact.metric, fact.fiscal_year, fact.fiscal_period)] = fact

        metric_years: set[tuple[str, int]] = {
            (m, fy) for (m, fy, _) in latest_direct if m in CUMULATIVE_ADDITIVE_METRICS
        } | {(m, fy) for (m, fy, _) in ytd_store}

        for metric, fy in sorted(metric_years):
            q1 = latest_direct.get((metric, fy, "Q1"))
            q2 = latest_direct.get((metric, fy, "Q2"))
            q3 = latest_direct.get((metric, fy, "Q3"))
            q4 = latest_direct.get((metric, fy, "Q4"))
            fy_fact = latest_direct.get((metric, fy, "FY"))
            ytd6 = ytd_store.get((metric, fy, "YTD6"))
            ytd9 = ytd_store.get((metric, fy, "YTD9"))

            if q2 is None and ytd6 is not None and q1 is not None:
                q2_val = ytd6.value - q1.value
                key = (metric, fy, "Q2", ytd6.filed_at, ytd6.accession_no)
                if key not in chosen:
                    q2 = FinancialFact(
                        ticker=ticker,
                        metric=metric,
                        fiscal_year=fy,
                        fiscal_period="Q2",
                        period_end=ytd6.period_end,
                        filed_at=ytd6.filed_at,
                        accession_no=ytd6.accession_no,
                        value=q2_val,
                        unit=ytd6.unit,
                        cache_record_id=cache_record_id,
                        period_start=q1.period_end,
                        duration_days=90,
                        form_type=ytd6.form_type,
                        xbrl_tag=f"{ytd6.xbrl_tag}:derived_q2",
                        is_derived=True,
                        currency=ytd6.currency,
                    )
                    chosen[key] = q2

            if q3 is None and ytd9 is not None:
                prior_6m = (
                    ytd6.value
                    if ytd6 is not None
                    else ((q1.value + q2.value) if (q1 is not None and q2 is not None) else None)
                )
                if prior_6m is not None:
                    q3_val = ytd9.value - prior_6m
                    key = (metric, fy, "Q3", ytd9.filed_at, ytd9.accession_no)
                    if key not in chosen:
                        q3 = FinancialFact(
                            ticker=ticker,
                            metric=metric,
                            fiscal_year=fy,
                            fiscal_period="Q3",
                            period_end=ytd9.period_end,
                            filed_at=ytd9.filed_at,
                            accession_no=ytd9.accession_no,
                            value=q3_val,
                            unit=ytd9.unit,
                            cache_record_id=cache_record_id,
                            period_start=ytd6.period_end if ytd6 is not None else None,
                            duration_days=90,
                            form_type=ytd9.form_type,
                            xbrl_tag=f"{ytd9.xbrl_tag}:derived_q3",
                            is_derived=True,
                            currency=ytd9.currency,
                        )
                        chosen[key] = q3

            if q4 is None and fy_fact is not None:
                prior_9m: float | None = None
                prior_end: str | None = None
                if ytd9 is not None:
                    prior_9m = ytd9.value
                    prior_end = ytd9.period_end
                elif q1 is not None and q2 is not None and q3 is not None:
                    prior_9m = q1.value + q2.value + q3.value
                    prior_end = q3.period_end
                if prior_9m is not None:
                    q4_val = fy_fact.value - prior_9m
                    key = (metric, fy, "Q4", fy_fact.filed_at, fy_fact.accession_no)
                    if key not in chosen:
                        chosen[key] = FinancialFact(
                            ticker=ticker,
                            metric=metric,
                            fiscal_year=fy,
                            fiscal_period="Q4",
                            period_end=fy_fact.period_end,
                            filed_at=fy_fact.filed_at,
                            accession_no=fy_fact.accession_no,
                            value=q4_val,
                            unit=fy_fact.unit,
                            cache_record_id=cache_record_id,
                            period_start=prior_end,
                            duration_days=90,
                            form_type=fy_fact.form_type,
                            xbrl_tag=f"{fy_fact.xbrl_tag}:derived_q4",
                            is_derived=True,
                            currency=fy_fact.currency,
                        )

    def _derive_canonical_composites(
        self,
        chosen: dict[tuple[str, int, str, str, str], FinancialFact],
        ticker: str,
        cache_record_id: str,
    ) -> None:
        """Derive total_debt, gross_profit, and cash+STI cleanly when components exist."""
        by_filing: dict[tuple[int, str, str, str], dict[str, FinancialFact]] = {}
        for fact in chosen.values():
            by_filing.setdefault(
                (fact.fiscal_year, fact.fiscal_period, fact.filed_at, fact.accession_no), {}
            )[fact.metric] = fact

        for (fy, fp, filed_at, accn), metrics in by_filing.items():
            if "total_debt" not in metrics:
                st_debt = metrics.get("short_term_debt")
                lt_debt = metrics.get("long_term_debt")
                leases = metrics.get("lease_liabilities")
                if st_debt is not None or lt_debt is not None:
                    ref = lt_debt or st_debt
                    assert ref is not None
                    total = (
                        (st_debt.value if st_debt is not None else 0.0)
                        + (lt_debt.value if lt_debt is not None else 0.0)
                        + (leases.value if leases is not None else 0.0)
                    )
                    chosen[("total_debt", fy, fp, filed_at, accn)] = FinancialFact(
                        ticker=ticker,
                        metric="total_debt",
                        fiscal_year=fy,
                        fiscal_period=fp,
                        period_end=ref.period_end,
                        filed_at=filed_at,
                        accession_no=accn,
                        value=total,
                        unit=ref.unit,
                        cache_record_id=cache_record_id,
                        form_type=ref.form_type,
                        xbrl_tag="derived:short_term_debt+long_term_debt+leases",
                        is_derived=True,
                        currency=ref.currency,
                    )

            if "cash_and_short_term_investments" not in metrics:
                cash = metrics.get("cash_and_equivalents")
                sti = metrics.get("short_term_investments")
                if cash is not None and sti is not None:
                    chosen[("cash_and_short_term_investments", fy, fp, filed_at, accn)] = (
                        FinancialFact(
                            ticker=ticker,
                            metric="cash_and_short_term_investments",
                            fiscal_year=fy,
                            fiscal_period=fp,
                            period_end=cash.period_end,
                            filed_at=filed_at,
                            accession_no=accn,
                            value=cash.value + sti.value,
                            unit=cash.unit,
                            cache_record_id=cache_record_id,
                            form_type=cash.form_type,
                            xbrl_tag="derived:cash+short_term_investments",
                            is_derived=True,
                            currency=cash.currency,
                        )
                    )

            if "gross_profit" not in metrics:
                rev = metrics.get("revenue")
                cogs = metrics.get("cost_of_revenue")
                if rev is not None and cogs is not None:
                    chosen[("gross_profit", fy, fp, filed_at, accn)] = FinancialFact(
                        ticker=ticker,
                        metric="gross_profit",
                        fiscal_year=fy,
                        fiscal_period=fp,
                        period_end=rev.period_end,
                        filed_at=filed_at,
                        accession_no=accn,
                        value=rev.value - cogs.value,
                        unit=rev.unit,
                        cache_record_id=cache_record_id,
                        period_start=rev.period_start,
                        duration_days=rev.duration_days,
                        form_type=rev.form_type,
                        xbrl_tag="derived:revenue-cost_of_revenue",
                        is_derived=True,
                        currency=rev.currency,
                    )

    def fetch_fundamentals(self, ticker: str) -> FundamentalsFetchResult:
        """Fetch SEC XBRL companyfacts JSON for a ticker with reconciliation checks."""
        normalized = ticker.strip().upper()
        cik, entity_name = self.resolve_cik(normalized)
        url = SEC_COMPANYFACTS_URL_TEMPLATE.format(cik=cik)
        payload = self._get_json(url)
        facts = self.parse_companyfacts_json(normalized, payload, cache_record_id="")
        warnings = run_accounting_reconciliation(facts)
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
                "reconciliation_warnings": warnings,
            },
            summary_text=(
                f"SEC XBRL companyfacts for {normalized} "
                f"({len(facts)} normalized facts, {len(warnings)} reconciliation warnings)"
            ),
            facts=facts,
            reconciliation_warnings=warnings,
        )

    def fetch_filings(self, ticker: str) -> FilingsFetchResult:
        """Fetch multi-form SEC submissions catalog plus 10-K/10-Q/8-K text chunks."""
        normalized = ticker.strip().upper()
        cik, resolved_name = self.resolve_cik(normalized)
        submissions_url = SEC_SUBMISSIONS_URL_TEMPLATE.format(cik=cik)
        submissions_payload = self._get_json(submissions_url)
        company_name, sector, industry, business_model, fye, filings = self.parse_submissions_json(
            normalized, submissions_payload
        )
        if company_name == normalized and resolved_name:
            company_name = resolved_name

        chunks: list[FilingChunk] = []
        insider_txns: list[InsiderTransaction] = []
        chunk_idx = 0

        try:
            from edgar.entity.core import Company
            from edgar.settings import set_identity

            self.rate_limiter.acquire()
            set_identity(self.user_agent)
            company = Company(normalized)
            for form_query, max_count in (("10-K", 1), ("10-Q", 1), ("8-K", 2)):
                self.rate_limiter.acquire()
                form_filings = company.get_filings(form=form_query)
                if form_filings is None:
                    continue
                latest_items = form_filings.latest(max_count)
                if latest_items is None:
                    continue
                filing_list = latest_items if isinstance(latest_items, list) else [latest_items]
                for item in filing_list:
                    if item is None:
                        continue
                    f_date = _clean_str(
                        getattr(item, "filing_date", None),
                        default=datetime.now(UTC).date().isoformat(),
                    )
                    accn = _clean_str(getattr(item, "accession_no", None))
                    self.rate_limiter.acquire()
                    text_method = getattr(item, "text", None)
                    filing_text = _clean_str(text_method()) if callable(text_method) else ""
                    sections = _extract_filing_sections(item, form_query, filing_text)
                    for sec_title, sec_body in sections:
                        for segment in _chunk_text(sec_body, max_chars=2400)[:4]:
                            chunks.append(
                                FilingChunk(
                                    cache_record_id="",
                                    ticker=normalized,
                                    form_type=form_query,
                                    section_title=sec_title,
                                    filed_at=f_date,
                                    chunk_index=chunk_idx,
                                    content=segment,
                                    accession_no=accn,
                                )
                            )
                            chunk_idx += 1
        except Exception:
            # Preserve submissions catalog even if full-text extraction partially fails.
            pass

        today_iso = datetime.now(UTC).date().isoformat()
        latest_filed = max((f.filed_at for f in filings), default=today_iso)
        latest_report = max(
            (f.report_date for f in filings if f.report_date),
            default=latest_filed,
        )
        primary_accn = filings[0].accession_no if filings else f"submissions/CIK{cik}.json"
        return FilingsFetchResult(
            as_of_date=latest_report,
            filed_at=latest_filed,
            endpoint_or_accession=primary_accn,
            raw_json={
                "ticker": normalized,
                "company_name": company_name,
                "cik": cik,
                "sector": sector,
                "industry": industry,
                "business_model": business_model,
                "fiscal_year_end_mmdd": fye,
                "filing_count": len(filings),
                "chunk_count": len(chunks),
                "forms_covered": sorted({f.form_type for f in filings}),
            },
            summary_text=(
                f"SEC submissions for {normalized}: {len(filings)} filings "
                f"({len(chunks)} indexed text chunks)"
            ),
            company_name=company_name,
            cik=cik,
            sector=sector,
            industry=industry,
            business_model=business_model,
            fiscal_year_end_mmdd=fye,
            filings=filings,
            chunks=chunks,
            insider_transactions=insider_txns,
        )
