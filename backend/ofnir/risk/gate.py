"""Context-aware, non-overridable deterministic Hard Risk Gate."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from ofnir.quant.fundamentals import FINANCIAL_MODELS, QuantMetricsReport
from ofnir.storage.models import FilingChunk

RiskGateStatus = Literal["CLEAR", "CAUTION", "VETO", "INSUFFICIENT_DATA"]
RiskSeverity = Literal["VETO", "CAUTION", "INFO"]

_GOING_CONCERN_POSITIVE = re.compile(
    r"substantial\s+doubt\s+(?:exists\s+)?(?:about|regarding)\s+(?:the\s+company['\u2019]?s\s+|our\s+)?"
    r"ability\s+to\s+continue\s+as\s+a\s+going\s+concern",
    re.I,
)
_GOING_CONCERN_NEGATED = re.compile(
    r"(?:no|not|without)\s+substantial\s+doubt\s+(?:about|regarding)\s+"
    r"(?:the\s+company['\u2019]?s\s+|our\s+)?ability\s+to\s+continue\s+as\s+a\s+going\s+concern",
    re.I,
)
_MATERIAL_WEAKNESS_POSITIVE = re.compile(
    r"(?:identified|concluded|exists|remediating)\s+(?:a\s+)?material\s+weakness(?:es)?",
    re.I,
)
_MATERIAL_WEAKNESS_NEGATED = re.compile(
    r"no\s+material\s+weakness(?:es)?",
    re.I,
)
_COVENANT_BREACH = re.compile(
    r"(?:covenant\s+(?:waiver|default|breach)|event\s+of\s+default\s+under\s+(?:our|the)\s+credit)",
    re.I,
)


class RiskFlag(BaseModel):
    """Single structured risk finding with deterministic metric or filing citation."""

    code: str
    severity: RiskSeverity
    title: str
    detail: str
    metric_value: float | None = None
    threshold: float | None = None
    cache_record_id: str | None = None
    filing_section: str | None = None


class RiskGateResult(BaseModel):
    """Non-overridable deterministic risk gate verdict."""

    ticker: str
    status: RiskGateStatus
    is_overridable: bool = False
    veto_count: int = 0
    caution_count: int = 0
    missing_required_inputs: list[str] = Field(default_factory=list)
    flags: list[RiskFlag] = Field(default_factory=list)
    summary: str = ""


def _scan_filing_chunks(chunks: list[FilingChunk]) -> list[RiskFlag]:
    flags: list[RiskFlag] = []
    seen_codes: set[str] = set()
    for chunk in chunks:
        text = chunk.content
        if (
            "GOING_CONCERN_WARNING" not in seen_codes
            and _GOING_CONCERN_POSITIVE.search(text)
            and not _GOING_CONCERN_NEGATED.search(text)
        ):
            seen_codes.add("GOING_CONCERN_WARNING")
            flags.append(
                RiskFlag(
                    code="GOING_CONCERN_WARNING",
                    severity="VETO",
                    title="Going-Concern Warning in SEC Filing",
                    detail=(
                        f"Filing ({chunk.form_type}, {chunk.filed_at}) discloses substantial doubt "
                        "regarding ability to continue as a going concern."
                    ),
                    cache_record_id=chunk.cache_record_id or None,
                    filing_section=chunk.section_title,
                )
            )
        if (
            "MATERIAL_WEAKNESS" not in seen_codes
            and _MATERIAL_WEAKNESS_POSITIVE.search(text)
            and not _MATERIAL_WEAKNESS_NEGATED.search(text)
        ):
            seen_codes.add("MATERIAL_WEAKNESS")
            flags.append(
                RiskFlag(
                    code="MATERIAL_WEAKNESS",
                    severity="CAUTION",
                    title="Internal Control Material Weakness",
                    detail=(
                        f"Filing ({chunk.form_type}, {chunk.filed_at}) reports an internal "
                        "control material weakness."
                    ),
                    cache_record_id=chunk.cache_record_id or None,
                    filing_section=chunk.section_title,
                )
            )
        if "COVENANT_DISTRESS" not in seen_codes and _COVENANT_BREACH.search(text):
            seen_codes.add("COVENANT_DISTRESS")
            flags.append(
                RiskFlag(
                    code="COVENANT_DISTRESS",
                    severity="CAUTION",
                    title="Debt Covenant Waiver or Default Mentioned",
                    detail=(
                        f"Filing ({chunk.form_type}, {chunk.filed_at}) references debt covenant "
                        "waivers or credit facility default language."
                    ),
                    cache_record_id=chunk.cache_record_id or None,
                    filing_section=chunk.section_title,
                )
            )
    return flags


def evaluate_hard_risk_gate(
    quant: QuantMetricsReport,
    filing_chunks: list[FilingChunk] | None = None,
    reconciliation_warnings: list[str] | None = None,
) -> RiskGateResult:
    """Evaluate deterministic, business-model-aware Hard Risk Gate rules."""
    flags: list[RiskFlag] = []
    missing: list[str] = []
    model = quant.business_model
    is_financial = model in FINANCIAL_MODELS
    is_reit = model == "reit"

    if quant.reporting_basis == "INSUFFICIENT":
        missing.append("annual_financial_statements")
    if quant.current_price is None:
        missing.append("current_price")
    if quant.revenue is None:
        missing.append("revenue")
    if quant.net_income is None:
        missing.append("net_income")
    if quant.shareholders_equity is None:
        missing.append("shareholders_equity")
    if not is_financial and quant.operating_cash_flow is None:
        missing.append("operating_cash_flow")

    # 1. Filing text forensic checks (apply even when partial numbers exist)
    flags.extend(_scan_filing_chunks(filing_chunks or []))

    # 2. Accounting reconciliation warnings
    if reconciliation_warnings:
        flags.append(
            RiskFlag(
                code="ACCOUNTING_RECONCILIATION_WARNING",
                severity="CAUTION",
                title="Financial Statement Reconciliation Discrepancy",
                detail="; ".join(reconciliation_warnings[:3]),
            )
        )

    # 3. Solvency & coverage (context-aware by business model)
    if is_financial:
        if quant.equity_to_assets is not None and quant.equity_to_assets < 0.05:
            flags.append(
                RiskFlag(
                    code="BANK_THIN_CAPITAL_RATIO",
                    severity="VETO",
                    title="Thin Bank/Insurer Equity-to-Assets Capital Buffer",
                    detail=f"Equity/Assets is {quant.equity_to_assets:.2%} (< 5.0% floor).",
                    metric_value=quant.equity_to_assets,
                    threshold=0.05,
                )
            )
        elif quant.equity_to_assets is not None and quant.equity_to_assets < 0.075:
            flags.append(
                RiskFlag(
                    code="BANK_MODEST_CAPITAL_RATIO",
                    severity="CAUTION",
                    title="Modest Financial Capital Buffer",
                    detail=f"Equity/Assets is {quant.equity_to_assets:.2%} (< 7.5%).",
                    metric_value=quant.equity_to_assets,
                    threshold=0.075,
                )
            )
    else:
        # Operating, software, REIT, commodity, distressed
        if quant.interest_coverage is not None:
            veto_cov = 1.2 if is_reit else 1.5
            caution_cov = 2.2 if is_reit else 3.0
            if quant.interest_coverage < veto_cov:
                flags.append(
                    RiskFlag(
                        code="SEVERE_INTEREST_COVERAGE_DISTRESS",
                        severity="VETO",
                        title="Severe Interest Coverage Distress",
                        detail=(
                            f"EBIT / Interest coverage is {quant.interest_coverage:.2f}x "
                            f"(below {veto_cov:.1f}x hard floor)."
                        ),
                        metric_value=quant.interest_coverage,
                        threshold=veto_cov,
                    )
                )
            elif quant.interest_coverage < caution_cov:
                flags.append(
                    RiskFlag(
                        code="WEAK_INTEREST_COVERAGE",
                        severity="CAUTION",
                        title="Weak Interest Coverage",
                        detail=(
                            f"EBIT / Interest coverage is {quant.interest_coverage:.2f}x "
                            f"(below {caution_cov:.1f}x)."
                        ),
                        metric_value=quant.interest_coverage,
                        threshold=caution_cov,
                    )
                )

        if not is_reit and quant.net_debt_to_ebitda is not None:
            if quant.net_debt_to_ebitda > 6.0:
                flags.append(
                    RiskFlag(
                        code="EXTREME_LEVERAGE",
                        severity="VETO",
                        title="Extreme Net Debt / EBITDA Leverage",
                        detail=(f"Net Debt / EBITDA is {quant.net_debt_to_ebitda:.2f}x (> 6.0x)."),
                        metric_value=quant.net_debt_to_ebitda,
                        threshold=6.0,
                    )
                )
            elif quant.net_debt_to_ebitda > 3.5:
                flags.append(
                    RiskFlag(
                        code="ELEVATED_LEVERAGE",
                        severity="CAUTION",
                        title="Elevated Net Debt / EBITDA",
                        detail=(f"Net Debt / EBITDA is {quant.net_debt_to_ebitda:.2f}x (> 3.5x)."),
                        metric_value=quant.net_debt_to_ebitda,
                        threshold=3.5,
                    )
                )

        if quant.forensics.altman_zone == "distress" and quant.forensics.altman_z_score is not None:
            flags.append(
                RiskFlag(
                    code="ALTMAN_Z_DISTRESS",
                    severity="VETO" if quant.forensics.altman_z_score < 1.2 else "CAUTION",
                    title="Altman Z-Score Distress Zone",
                    detail=(
                        f"Altman Z-Score is {quant.forensics.altman_z_score:.2f} (< 1.81 distress)."
                    ),
                    metric_value=quant.forensics.altman_z_score,
                    threshold=1.81,
                )
            )

    # 4. Cash-flow quality & earnings divergence
    if not is_financial:
        if quant.consecutive_negative_fcf_years >= 3:
            flags.append(
                RiskFlag(
                    code="PERSISTENT_NEGATIVE_FCF",
                    severity="VETO",
                    title="Persistent Negative Free Cash Flow",
                    detail=(
                        f"Free cash flow has been negative for "
                        f"{quant.consecutive_negative_fcf_years} consecutive fiscal years."
                    ),
                    metric_value=float(quant.consecutive_negative_fcf_years),
                    threshold=3.0,
                )
            )
        elif quant.consecutive_negative_fcf_years == 2:
            flags.append(
                RiskFlag(
                    code="NEGATIVE_FCF_STREAK",
                    severity="CAUTION",
                    title="Two Consecutive Negative FCF Years",
                    detail="Free cash flow has been negative for 2 consecutive years.",
                    metric_value=2.0,
                    threshold=2.0,
                )
            )

        if (
            quant.net_income is not None
            and quant.net_income > 0
            and quant.operating_cash_flow is not None
            and quant.operating_cash_flow < 0
        ):
            flags.append(
                RiskFlag(
                    code="POSITIVE_NI_NEGATIVE_OCF_DIVERGENCE",
                    severity="VETO",
                    title="Severe Earnings-to-Cash-Flow Divergence",
                    detail=(
                        f"Reported positive Net Income (${quant.net_income:,.0f}) while "
                        f"Operating Cash Flow was negative (${quant.operating_cash_flow:,.0f})."
                    ),
                    metric_value=quant.forensics.ocf_to_net_income,
                    threshold=0.0,
                )
            )
        elif (
            quant.forensics.fcf_to_net_income is not None
            and quant.forensics.fcf_to_net_income < 0.45
            and not is_reit
        ):
            flags.append(
                RiskFlag(
                    code="LOW_CASH_CONVERSION",
                    severity="CAUTION",
                    title="Weak FCF-to-Net-Income Conversion",
                    detail=(
                        f"FCF / Net Income is {quant.forensics.fcf_to_net_income:.2f}x (< 0.45x)."
                    ),
                    metric_value=quant.forensics.fcf_to_net_income,
                    threshold=0.45,
                )
            )

        if (
            quant.forensics.beneish_manipulation_flag
            and quant.forensics.beneish_m_score is not None
        ):
            flags.append(
                RiskFlag(
                    code="BENEISH_M_SCORE_FLAG",
                    severity="CAUTION",
                    title="Elevated Beneish M-Score Earnings Manipulation Risk",
                    detail=(f"Beneish M-Score is {quant.forensics.beneish_m_score:.2f} (> -1.78)."),
                    metric_value=quant.forensics.beneish_m_score,
                    threshold=-1.78,
                )
            )

    # 5. Severe shareholder dilution & SBC drag
    if quant.share_dilution_1y is not None:
        if quant.share_dilution_1y > 0.10:
            flags.append(
                RiskFlag(
                    code="SEVERE_SHARE_DILUTION",
                    severity="VETO",
                    title="Severe Annual Share Dilution",
                    detail=(
                        f"Diluted share count expanded {quant.share_dilution_1y:.1%} YoY (> 10%)."
                    ),
                    metric_value=quant.share_dilution_1y,
                    threshold=0.10,
                )
            )
        elif quant.share_dilution_1y > 0.04:
            flags.append(
                RiskFlag(
                    code="ELEVATED_SHARE_DILUTION",
                    severity="CAUTION",
                    title="Elevated Share Dilution",
                    detail=(
                        f"Diluted share count expanded {quant.share_dilution_1y:.1%} YoY (> 4%)."
                    ),
                    metric_value=quant.share_dilution_1y,
                    threshold=0.04,
                )
            )

    if quant.sbc_to_revenue is not None and quant.sbc_to_revenue > 0.12:
        flags.append(
            RiskFlag(
                code="ELEVATED_SBC_OVERHANG",
                severity="CAUTION",
                title="Elevated Stock-Based Compensation Burden",
                detail=f"SBC is {quant.sbc_to_revenue:.1%} of revenue (> 12%).",
                metric_value=quant.sbc_to_revenue,
                threshold=0.12,
            )
        )

    # 6. Liquidity risk (illiquid micro-cap check when volume bars are available)
    if (
        quant.momentum.avg_daily_dollar_volume_20d is not None
        and quant.momentum.avg_daily_dollar_volume_20d < 1_000_000.0
    ):
        flags.append(
            RiskFlag(
                code="LOW_TRADING_LIQUIDITY",
                severity="CAUTION",
                title="Low Average Daily Dollar Volume",
                detail=(
                    f"20-day average dollar volume is "
                    f"${quant.momentum.avg_daily_dollar_volume_20d:,.0f} (< $1M)."
                ),
                metric_value=quant.momentum.avg_daily_dollar_volume_20d,
                threshold=1_000_000.0,
            )
        )

    veto_count = sum(1 for flag in flags if flag.severity == "VETO")
    caution_count = sum(1 for flag in flags if flag.severity == "CAUTION")

    # Non-overridable status resolution: VETO > INSUFFICIENT_DATA > CAUTION > CLEAR
    if veto_count > 0:
        status: RiskGateStatus = "VETO"
        summary = f"HARD VETO ({veto_count} veto, {caution_count} caution flags): {flags[0].title}."
    elif missing:
        status = "INSUFFICIENT_DATA"
        summary = (
            f"INSUFFICIENT DATA: missing {', '.join(missing)}. "
            "Cannot grant CLEAR status without required financial evidence."
        )
    elif caution_count > 0:
        status = "CAUTION"
        summary = f"CAUTION ({caution_count} flags): review risks before committing capital."
    else:
        status = "CLEAR"
        summary = "CLEAR: no hard forensic, solvency, liquidity, or dilution gate tripped."

    return RiskGateResult(
        ticker=quant.ticker,
        status=status,
        is_overridable=False,
        veto_count=veto_count,
        caution_count=caution_count,
        missing_required_inputs=missing,
        flags=flags,
        summary=summary,
    )
