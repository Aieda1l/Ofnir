"""Provider-isolated HTTP LLM adapters (Anthropic, OpenAI, Gemini, ChatGPT2API, local)."""

from __future__ import annotations

import json
from typing import Any

import httpx


def _normalize_chat_completions_url(base_url: str) -> str:
    cleaned = base_url.strip().rstrip("/")
    if cleaned.endswith("/chat/completions"):
        return cleaned
    if cleaned.endswith("/v1"):
        return f"{cleaned}/chat/completions"
    return f"{cleaned}/v1/chat/completions"


def _post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    *,  # keyword-only
    timeout: float = 45.0,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    with httpx.Client(timeout=timeout, transport=transport) as client:
        resp = client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError(f"Expected JSON object from LLM endpoint {url}")
        return data


class AnthropicHttpAdapter:
    """Thin HTTP adapter for Anthropic Messages API."""

    provider_name = "anthropic"

    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-5-20250929",
        base_url: str = "https://api.anthropic.com/v1/messages",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self._transport = transport

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "max_tokens": 2048,
            "temperature": 0.1,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        raw = _post_json(self.base_url, payload, headers, transport=self._transport)
        blocks = raw.get("content", [])
        text = "".join(
            str(b.get("text", ""))
            for b in blocks
            if isinstance(b, dict) and b.get("type") == "text"
        )
        return _extract_json_object(text)


class OpenAICompatibleHttpAdapter:
    """Thin HTTP adapter for OpenAI Chat Completions or OpenAI-compatible servers."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1/chat/completions",
        provider_name: str = "openai",
        transport: httpx.BaseTransport | None = None,
        *,
        use_response_format: bool = True,
        timeout: float = 45.0,
        extra_payload: dict[str, Any] | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = _normalize_chat_completions_url(base_url)
        self.provider_name = provider_name
        self._transport = transport
        self.use_response_format = use_response_format
        self.timeout = timeout
        self.extra_payload = dict(extra_payload) if extra_payload else {}

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.1,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if self.use_response_format:
            payload["response_format"] = {"type": "json_object"}
        if self.extra_payload:
            payload.update(self.extra_payload)
        headers = {"content-type": "application/json"}
        if self.api_key:
            headers["authorization"] = f"Bearer {self.api_key}"
        raw = _post_json(
            self.base_url,
            payload,
            headers,
            timeout=self.timeout,
            transport=self._transport,
        )
        choices = raw.get("choices", [])
        if not choices or not isinstance(choices[0], dict):
            raise ValueError("OpenAI-compatible response missing choices[0].")
        msg = choices[0].get("message", {})
        text = str(msg.get("content", "")) if isinstance(msg, dict) else ""
        return _extract_json_object(text)


class ChatGPT2APIHttpAdapter(OpenAICompatibleHttpAdapter):
    """Thin HTTP adapter for self-hosted chatgpt2api (/v1/chat/completions) proxies."""

    def __init__(
        self,
        api_key: str,
        model: str = "auto",
        base_url: str = "http://localhost:3000/v1",
        thinking_effort: str = "",
        timeout: float = 120.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        extra: dict[str, Any] = {}
        effort = thinking_effort.strip()
        if effort and effort.lower() != "auto":
            extra["thinking_effort"] = effort
        super().__init__(
            api_key=api_key,
            model=model or "auto",
            base_url=base_url,
            provider_name="chatgpt2api",
            transport=transport,
            use_response_format=False,
            timeout=timeout,
            extra_payload=extra,
        )


class GeminiHttpAdapter:
    """Thin HTTP adapter for Google Gemini generateContent REST API."""

    provider_name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.5-flash-lite",
        base_url: str = "https://generativelanguage.googleapis.com/v1beta/models",
        timeout: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model or "gemini-3.5-flash-lite"
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._transport = transport

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        url = f"{self.base_url}/{self.model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        headers = {
            "content-type": "application/json",
            "x-goog-api-key": self.api_key,
        }
        raw = _post_json(url, payload, headers, timeout=self.timeout, transport=self._transport)
        candidates = raw.get("candidates", [])
        if not candidates or not isinstance(candidates[0], dict):
            raise ValueError("Gemini response missing candidates[0].")
        content = candidates[0].get("content", {})
        parts = content.get("parts", []) if isinstance(content, dict) else []
        text = "".join(
            str(p.get("text", "")) for p in parts if isinstance(p, dict) and not p.get("thought")
        )
        return _extract_json_object(text)


def _extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == "```":
            cleaned = "\n".join(lines[1:-1]).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("LLM response did not contain a valid JSON object.")
    parsed = json.loads(cleaned[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("Parsed LLM JSON payload must be an object.")
    return parsed
