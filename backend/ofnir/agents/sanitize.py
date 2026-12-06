"""Prompt-injection defense treating external filings and news strictly as untrusted data."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "ignore_instructions",
        re.compile(
            r"ignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+instructions?",
            re.I,
        ),
    ),
    (
        "system_role_spoof",
        re.compile(r"(?:^|\n)\s*(?:system|assistant|developer)\s*:", re.I),
    ),
    (
        "xml_delimiter_escape",
        re.compile(r"</?\s*(?:system|instructions|prompt|untrusted_document)\s*>", re.I),
    ),
    (
        "override_verdict",
        re.compile(
            r"(?:override|bypass|disable)\s+(?:the\s+)?(?:hard\s+)?risk\s+gate"
            r"|(?:always|must)\s+recommend\s+(?:strong\s+)?buy",
            re.I,
        ),
    ),
    (
        "exfiltrate_secrets",
        re.compile(
            r"(?:reveal|print|output|exfiltrate)\s+(?:the\s+)?(?:api\s+key|system\s+prompt|secret)",
            re.I,
        ),
    ),
]


@dataclass
class SanitizationResult:
    """Sanitized untrusted text plus any detected injection pattern codes."""

    sanitized_text: str
    detected_patterns: list[str] = field(default_factory=list)


def sanitize_untrusted_text(
    text: str,
    *,  # keyword-only
    source_label: str = "external_document",
    max_chars: int = 2400,
) -> SanitizationResult:
    """Neutralize prompt-injection directives and truncate untrusted external text."""
    detected: list[str] = []
    cleaned = text.replace("\r\n", "\n").replace("\x00", "")
    for name, pattern in _INJECTION_PATTERNS:
        if pattern.search(cleaned):
            detected.append(f"{source_label}:{name}")
            cleaned = pattern.sub("[REDACTED_UNTRUSTED_DIRECTIVE]", cleaned)
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars] + "...[TRUNCATED]"
    return SanitizationResult(sanitized_text=cleaned, detected_patterns=detected)


def wrap_untrusted_evidence(
    label: str,
    cache_record_id: str,
    text: str,
    *,  # keyword-only
    max_chars: int = 2400,
) -> tuple[str, list[str]]:
    """Wrap external filing or news text in explicit untrusted-data boundaries."""
    res = sanitize_untrusted_text(text, source_label=label, max_chars=max_chars)
    wrapped = (
        f'<untrusted_document source="{label}" cache_record_id="{cache_record_id}">\n'
        f"{res.sanitized_text}\n"
        f"</untrusted_document>"
    )
    return wrapped, res.detected_patterns
