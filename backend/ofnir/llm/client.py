"""Provider-agnostic LLM protocol, cross-provider router, and deterministic offline client."""

from __future__ import annotations

import json
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel

from ofnir.config import Settings
from ofnir.providers.llm_adapters import (
    AnthropicHttpAdapter,
    ChatGPT2APIHttpAdapter,
    GeminiHttpAdapter,
    OpenAICompatibleHttpAdapter,
)


@runtime_checkable
class LLMClient(Protocol):
    """Minimal structured-JSON LLM completion contract."""

    provider_name: str
    model: str

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Return a parsed JSON object for the given system and user prompts."""
        ...


class LLMRouteAssignment(BaseModel):
    """Audit metadata identifying which provider and model served each agent role."""

    role: str
    provider_name: str
    model: str
    is_offline_deterministic: bool = False


class DeterministicOfflineLLMClient:
    """Zero-network deterministic client for offline fixture mode and testing."""

    provider_name = "offline_deterministic"
    model = "ofnir-deterministic-analyst-v1"

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        del system_prompt
        # Parse structured context header embedded by the agent pipeline
        marker = "OFNIR_STRUCTURED_CONTEXT_JSON:"
        idx = user_prompt.find(marker)
        ctx: dict[str, Any] = {}
        if idx != -1:
            raw_json = user_prompt[idx + len(marker) :].strip()
            end_marker = "\nEND_OFNIR_STRUCTURED_CONTEXT_JSON"
            end_idx = raw_json.find(end_marker)
            if end_idx != -1:
                raw_json = raw_json[:end_idx].strip()
            try:
                parsed = json.loads(raw_json)
                if isinstance(parsed, dict):
                    ctx = parsed
            except json.JSONDecodeError:
                ctx = {}

        role = str(ctx.get("role", "fundamental_footnote"))
        ticker = str(ctx.get("ticker", "UNKNOWN"))
        facts_cid = str(ctx.get("primary_facts_cache_id", ""))
        filing_cid = str(ctx.get("primary_filing_cache_id", facts_cid))
        filing_section = str(ctx.get("primary_filing_section", "Item 7 MD&A"))
        roic = ctx.get("roic")
        rev_g = ctx.get("revenue_growth_1y")
        op_margin = ctx.get("operating_margin")
        fv = ctx.get("fair_value_base")
        price = ctx.get("current_price")
        mos = ctx.get("margin_of_safety_base")
        piotroski = ctx.get("piotroski_f_score")
        risk_status = str(ctx.get("risk_gate_status", "CLEAR"))
        risk_flags = list(ctx.get("risk_flag_titles", []))
        qual_tier = str(ctx.get("business_quality_tier", "moderate"))
        val_tier = str(ctx.get("valuation_tier", "fairly_valued"))

        if role == "fundamental_footnote":
            claims: list[dict[str, Any]] = []
            if roic is not None:
                claims.append(
                    {
                        "claim_id": f"{ticker}-fund-1",
                        "category": "calculated_fact",
                        "statement": f"{ticker} generated deterministic ROIC of {roic:.1%}.",
                        "supporting_evidence": [
                            f"Deterministic XBRL NOPAT/IC calculation for {ticker}."
                        ],
                        "contradictory_evidence": [],
                        "assumptions": ["Uses 2% operating-cash floor on invested capital."],
                        "cache_record_id": facts_cid,
                        "filing_section": "Financial Statements",
                        "numeric_assertions": [
                            {"metric_key": "roic", "claimed_value": float(roic), "unit": "ratio"}
                        ],
                        "confidence": "high",
                    }
                )
            if op_margin is not None:
                claims.append(
                    {
                        "claim_id": f"{ticker}-fund-2",
                        "category": "reported_fact",
                        "statement": (
                            f"{ticker} reported operating margin of {op_margin:.1%} "
                            f"with 1Y revenue growth of {(rev_g or 0.0):.1%}."
                        ),
                        "supporting_evidence": [
                            f"Primary SEC filing statements ({filing_section})."
                        ],
                        "contradictory_evidence": [],
                        "assumptions": [],
                        "cache_record_id": filing_cid,
                        "filing_section": filing_section,
                        "numeric_assertions": [
                            {
                                "metric_key": "operating_margin",
                                "claimed_value": float(op_margin),
                                "unit": "ratio",
                            }
                        ],
                        "confidence": "high",
                    }
                )
            return {
                "summary": (
                    f"Fundamental review classifies {ticker} as {qual_tier} quality "
                    f"with {val_tier} pricing relative to intrinsic value."
                ),
                "key_findings": [
                    f"Business quality tier: {qual_tier}; valuation tier: {val_tier}.",
                    f"Hard Risk Gate status: {risk_status}.",
                ],
                "claims": claims,
                "red_flags": risk_flags[:3],
                "open_questions": [
                    "Monitor reinvestment runway and incremental ROIC in upcoming 10-Q filings."
                ],
            }

        if role == "forensic_auditor":
            claims = []
            if piotroski is not None:
                claims.append(
                    {
                        "claim_id": f"{ticker}-for-1",
                        "category": "calculated_fact",
                        "statement": (
                            f"{ticker} achieved Piotroski F-Score of {int(piotroski)}/9 "
                            f"under Hard Risk Gate status {risk_status}."
                        ),
                        "supporting_evidence": [
                            "Deterministic 9-signal Piotroski and filing audit."
                        ],
                        "contradictory_evidence": risk_flags[:2],
                        "assumptions": [],
                        "cache_record_id": facts_cid,
                        "filing_section": "Forensic Accounting",
                        "numeric_assertions": [
                            {
                                "metric_key": "piotroski_f_score",
                                "claimed_value": float(piotroski),
                                "unit": "score",
                            }
                        ],
                        "confidence": "high",
                    }
                )
            if risk_flags:
                claims.append(
                    {
                        "claim_id": f"{ticker}-for-2",
                        "category": "interpretation",
                        "statement": (
                            f"Forensic audit flagged {len(risk_flags)} risk condition(s): "
                            f"{', '.join(risk_flags[:3])}."
                        ),
                        "supporting_evidence": [
                            f"Filing and balance-sheet check ({filing_section})."
                        ],
                        "contradictory_evidence": [],
                        "assumptions": [],
                        "cache_record_id": filing_cid,
                        "filing_section": filing_section,
                        "numeric_assertions": [],
                        "confidence": "high",
                    }
                )
            return {
                "summary": (
                    f"Forensic audit reports Hard Risk Gate {risk_status} "
                    f"with {len(risk_flags)} flagged item(s)."
                ),
                "key_findings": risk_flags[:4]
                or ["No hard forensic or solvency red flags detected."],
                "claims": claims,
                "red_flags": risk_flags,
                "open_questions": [
                    "Verify working-capital accruals and footnote contingencies each quarter."
                ],
            }

        if role == "industry_moat":
            claims = [
                {
                    "claim_id": f"{ticker}-moat-1",
                    "category": "interpretation",
                    "statement": (
                        f"{ticker} exhibits a {qual_tier} competitive profile supported by "
                        f"primary disclosures in {filing_section}."
                    ),
                    "supporting_evidence": [f"SEC filing narrative ({filing_section})."],
                    "contradictory_evidence": (
                        ["Elevated market expectations compress margin of safety."]
                        if val_tier == "expensive"
                        else []
                    ),
                    "assumptions": [
                        "Assumes current industry structure remains stable over 3-5 years."
                    ],
                    "cache_record_id": filing_cid,
                    "filing_section": filing_section,
                    "numeric_assertions": [],
                    "confidence": "medium",
                }
            ]
            return {
                "summary": (
                    f"Industry & moat assessment indicates {qual_tier} durability for {ticker}."
                ),
                "key_findings": [
                    f"Competitive durability tier assessed as {qual_tier}.",
                    f"Current valuation posture is {val_tier}.",
                ],
                "claims": claims,
                "red_flags": ["Multiple compression risk if growth slows."]
                if val_tier == "expensive"
                else [],
                "open_questions": ["Track peer margin trends and customer retention disclosures."],
            }

        if role == "bull":
            claims = []
            if fv is not None and price is not None:
                claims.append(
                    {
                        "claim_id": f"{ticker}-bull-1",
                        "category": "forecast",
                        "statement": (
                            f"Intrinsic value ${float(fv):.2f} vs. spot ${float(price):.2f} "
                            f"implies margin of safety of {(mos or 0.0):.1%}."
                        ),
                        "supporting_evidence": ["Deterministic sector-aware valuation model."],
                        "contradictory_evidence": risk_flags[:2],
                        "assumptions": [
                            "Assumes sustainable reinvestment at historical capital returns."
                        ],
                        "cache_record_id": facts_cid,
                        "filing_section": "Valuation Engine",
                        "numeric_assertions": [
                            {
                                "metric_key": "fair_value_base",
                                "claimed_value": float(fv),
                                "unit": "USD",
                            },
                            {
                                "metric_key": "current_price",
                                "claimed_value": float(price),
                                "unit": "USD",
                            },
                        ],
                        "confidence": "medium",
                    }
                )
            return {
                "headline": (
                    f"Bull Case ({ticker}): Compounding potential anchored by {qual_tier} quality"
                ),
                "thesis_summary": (
                    f"If {ticker} sustains capital efficiency and disciplined reinvestment, "
                    f"intrinsic value can compound steadily over a 3-5 year horizon."
                ),
                "core_arguments": [
                    f"Quality profile rated {qual_tier} with transparent SEC reporting.",
                    f"Deterministic fair value base estimate sits at ${fv}.",
                ],
                "key_risks_or_falsifiers": [
                    "Sustained ROIC compression or unexpected balance-sheet leverage.",
                ],
                "claims": claims,
            }

        # Independent Bear Case
        bear_claims = [
            {
                "claim_id": f"{ticker}-bear-1",
                "category": "contradiction" if risk_flags else "assumption",
                "statement": (
                    f"Bear case flags Hard Risk Gate {risk_status} and valuation tier {val_tier} "
                    f"as primary sources of permanent capital loss or drawdown risk."
                ),
                "supporting_evidence": risk_flags[:3] or [f"Valuation tier is {val_tier}."],
                "contradictory_evidence": [f"Business quality tier is {qual_tier}."],
                "assumptions": ["Assumes mean reversion in margins and exit multiples."],
                "cache_record_id": filing_cid,
                "filing_section": filing_section,
                "numeric_assertions": (
                    [{"metric_key": "current_price", "claimed_value": float(price), "unit": "USD"}]
                    if price is not None
                    else []
                ),
                "confidence": "high" if risk_status == "VETO" else "medium",
            }
        ]
        return {
            "headline": (
                f"Bear Case ({ticker}): Downside from {risk_status} risk and {val_tier} multiple"
            ),
            "thesis_summary": (
                f"Permanent capital loss risk arises if {ticker} experiences margin fade, "
                f"multiple contraction, or balance-sheet stress."
            ),
            "core_arguments": risk_flags[:3]
            or [
                f"Current valuation posture ({val_tier}) leaves limited room for execution misses.",
                "Macro rate or demand shocks could compress terminal multiples.",
            ],
            "key_risks_or_falsifiers": [
                "Accelerating free cash flow growth paired with disciplined capital allocation.",
            ],
            "claims": bear_claims,
        }


class LLMRouter:
    """Routes specialist and adversarial roles across configured providers."""

    def __init__(
        self,
        primary_client: LLMClient,
        secondary_client: LLMClient | None = None,
    ) -> None:
        self.primary_client = primary_client
        self.secondary_client = secondary_client or primary_client

    @property
    def is_offline_deterministic(self) -> bool:
        return isinstance(self.primary_client, DeterministicOfflineLLMClient)

    def client_for_role(self, role: str) -> tuple[LLMClient, LLMRouteAssignment]:
        # Route Bear adversarial pass to a distinct secondary provider when available
        client = self.secondary_client if role == "bear" else self.primary_client
        assignment = LLMRouteAssignment(
            role=role,
            provider_name=client.provider_name,
            model=client.model,
            is_offline_deterministic=isinstance(client, DeterministicOfflineLLMClient),
        )
        return client, assignment


_PRIMARY_LLM_ALIASES: dict[str, str] = {
    "": "auto",
    "auto": "auto",
    "anthropic": "anthropic",
    "openai": "openai",
    "gemini": "gemini",
    "chatgpt2api": "chatgpt2api",
    "local": "local_openai_compatible",
    "local_llm": "local_openai_compatible",
    "local_openai_compatible": "local_openai_compatible",
    "offline": "offline_deterministic",
    "offline_deterministic": "offline_deterministic",
}

_SECONDARY_LLM_ALIASES: dict[str, str] = {
    **_PRIMARY_LLM_ALIASES,
    "same": "same",
    "primary": "same",
}


def build_llm_router(settings: Settings) -> LLMRouter:
    """Build a provider-agnostic router honoring offline mode, overrides, and diversity."""
    requested = settings.ofnir_primary_llm.strip().lower()
    if requested not in _PRIMARY_LLM_ALIASES:
        raise ValueError(
            f"Unsupported OFNIR_PRIMARY_LLM value: {settings.ofnir_primary_llm!r}. "
            "Expected one of: auto, anthropic, openai, gemini, chatgpt2api, local_llm, offline."
        )
    canonical_primary = _PRIMARY_LLM_ALIASES[requested]

    requested_secondary = settings.ofnir_secondary_llm.strip().lower()
    if requested_secondary not in _SECONDARY_LLM_ALIASES:
        raise ValueError(
            f"Unsupported OFNIR_SECONDARY_LLM value: {settings.ofnir_secondary_llm!r}. "
            "Expected one of: auto, same, anthropic, openai, gemini, chatgpt2api, "
            "local_llm, offline."
        )
    canonical_secondary = _SECONDARY_LLM_ALIASES[requested_secondary]

    if settings.ofnir_offline_fixture_mode or canonical_primary == "offline_deterministic":
        return LLMRouter(DeterministicOfflineLLMClient())

    available: list[LLMClient] = []
    if settings.anthropic_api_key:
        available.append(AnthropicHttpAdapter(api_key=settings.anthropic_api_key))
    if settings.openai_api_key:
        available.append(OpenAICompatibleHttpAdapter(api_key=settings.openai_api_key))
    if settings.gemini_api_key:
        available.append(
            GeminiHttpAdapter(api_key=settings.gemini_api_key, model=settings.gemini_model)
        )
    if settings.chatgpt2api_base_url:
        available.append(
            ChatGPT2APIHttpAdapter(
                api_key=settings.chatgpt2api_api_key,
                model=settings.chatgpt2api_model,
                base_url=settings.chatgpt2api_base_url,
                thinking_effort=settings.chatgpt2api_thinking_effort,
            )
        )
    if settings.ofnir_local_llm_base_url:
        available.append(
            OpenAICompatibleHttpAdapter(
                api_key="",
                model=settings.ofnir_local_llm_model,
                base_url=settings.ofnir_local_llm_base_url,
                provider_name="local_openai_compatible",
            )
        )

    if canonical_primary != "auto":
        selected = next((c for c in available if c.provider_name == canonical_primary), None)
        if selected is None:
            raise ValueError(
                f"OFNIR_PRIMARY_LLM={settings.ofnir_primary_llm!r} is not configured. "
                "Set its API key or base URL in .env."
            )
        available = [selected] + [c for c in available if c is not selected]

    if not available:
        return LLMRouter(DeterministicOfflineLLMClient())
    primary = available[0]
    if canonical_secondary == "auto":
        secondary = available[1] if len(available) >= 2 else primary
    elif canonical_secondary == "same":
        secondary = primary
    elif canonical_secondary == "offline_deterministic":
        secondary = DeterministicOfflineLLMClient()
    else:
        selected_secondary = next(
            (c for c in available if c.provider_name == canonical_secondary), None
        )
        if selected_secondary is None:
            raise ValueError(
                f"OFNIR_SECONDARY_LLM={settings.ofnir_secondary_llm!r} is not configured. "
                "Set its API key or base URL in .env."
            )
        secondary = selected_secondary
    return LLMRouter(primary_client=primary, secondary_client=secondary)
