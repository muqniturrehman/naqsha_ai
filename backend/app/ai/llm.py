"""OpenAI-compatible LLM client, plus a MockLLM for tests.

Design:
  * Zero third-party dependencies (stdlib `urllib` only), so the backend
    can run without `requests` or `httpx`.
  * Provider-agnostic: base URL, model and key all come from env; default
    is Groq's llama-3.3-70b-versatile (free tier) per CLAUDE.md.
  * Every call returns a `LLMResponse` with text, token usage and a
    rupees-and-pence cost estimate from the model price table below.
    Groq llama-3.3-70b is free; cost is still recorded as 0.
  * Retries: up to 3 attempts with exponential backoff on 429 / 5xx /
    connection errors.
  * `MockLLM` conforms to the same protocol and is what the tests and
    the no-credentials eval harness use.
"""
from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:  # pragma: no cover
    pass


logger = logging.getLogger(__name__)


# Prices in USD per 1 M tokens.  Groq entries are 0 because the tier is free.
PRICES = {
    "llama-3.3-70b-versatile": (0.0, 0.0),
    "llama-3.1-8b-instant":    (0.0, 0.0),
    "gpt-4o":                  (2.50, 10.00),
    "gpt-4o-mini":             (0.15, 0.60),
    "gpt-4.1":                 (2.00, 8.00),
    "gpt-4.1-mini":            (0.40, 1.60),
    # Fallback for unknown models: assumed free.
}


@dataclass
class LLMResponse:
    text: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    duration_s: float = 0.0
    raw: dict[str, Any] | None = None


class LLM(Protocol):
    def complete(
        self,
        messages: list[dict[str, str]],
        response_format: dict[str, Any] | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse: ...


# ---------- Real LLM ----------

class OpenAIClient:
    """Minimal OpenAI-compatible chat.completions client over stdlib urllib."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout_s: float = 60.0,
        max_retries: int = 3,
        backoff_base: float = 1.5,
    ):
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL",
                         "https://api.groq.com/openai/v1")).rstrip("/")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model or os.getenv("OPENAI_MODEL",
                                        "llama-3.3-70b-versatile")
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self.backoff_base = backoff_base

    def complete(
        self,
        messages: list[dict[str, str]],
        response_format: dict[str, Any] | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        if not self.api_key or self.api_key == "changeme":
            raise RuntimeError(
                "OpenAIClient: no OPENAI_API_KEY set in env (expected in "
                "backend/.env). Use MockLLM for offline runs."
            )
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format is not None:
            payload["response_format"] = response_format

        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        start = time.monotonic()
        last_err: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    wait = self.backoff_base ** attempt
                    logger.warning("LLM HTTP %d, retry in %.1fs", e.code, wait)
                    time.sleep(wait)
                    last_err = e
                    continue
                raise
            except urllib.error.URLError as e:
                if attempt < self.max_retries:
                    wait = self.backoff_base ** attempt
                    logger.warning("LLM URLError %s, retry in %.1fs", e, wait)
                    time.sleep(wait)
                    last_err = e
                    continue
                raise
        else:
            raise RuntimeError(f"LLM failed after {self.max_retries} retries: {last_err}")

        duration = time.monotonic() - start
        text = raw["choices"][0]["message"]["content"]
        usage = raw.get("usage", {}) or {}
        prompt_tokens = int(usage.get("prompt_tokens", 0))
        completion_tokens = int(usage.get("completion_tokens", 0))
        in_price, out_price = PRICES.get(self.model, (0.0, 0.0))
        cost = (prompt_tokens * in_price + completion_tokens * out_price) / 1_000_000
        resp = LLMResponse(
            text=text, model=self.model,
            prompt_tokens=prompt_tokens, completion_tokens=completion_tokens,
            cost_usd=cost, duration_s=duration, raw=raw,
        )
        logger.info(
            "LLM %s: %.2fs  in=%d out=%d cost=$%.4f",
            self.model, duration, prompt_tokens, completion_tokens, cost,
        )
        return resp


# ---------- Mock LLM ----------

@dataclass
class MockLLM:
    """A scriptable mock.

    If `responder` is supplied it is called with the messages list and must
    return a string.  Otherwise `canned` (a list of strings) is popped from
    the front on each call.  Once exhausted the mock raises.
    """
    responder: Callable[[list[dict[str, str]]], str] | None = None
    canned: list[str] = field(default_factory=list)
    calls: list[list[dict[str, str]]] = field(default_factory=list)
    model: str = "mock-llm"

    def complete(
        self,
        messages: list[dict[str, str]],
        response_format: dict[str, Any] | None = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        self.calls.append(messages)
        if self.responder is not None:
            text = self.responder(messages)
        elif self.canned:
            text = self.canned.pop(0)
        else:
            raise RuntimeError("MockLLM: no responder or canned responses left")
        return LLMResponse(
            text=text, model=self.model,
            prompt_tokens=sum(len(m.get("content", "")) for m in messages) // 4,
            completion_tokens=len(text) // 4,
            cost_usd=0.0,
            duration_s=0.001,
            raw=None,
        )


# ---------- Factory ----------

def default_llm() -> LLM:
    """Return the real client if a non-placeholder key is set, else a
    MockLLM wired to the library responder so demo flows work offline."""
    key = os.getenv("OPENAI_API_KEY", "")
    if key and key != "changeme":
        return OpenAIClient()
    logger.warning("No OPENAI_API_KEY set; using MockLLM with library responder.")
    # Imported lazily to avoid a cycle (mock_responders imports retrieval,
    # which imports plan models which import this module on some paths).
    from .mock_responders import library_responder
    return MockLLM(responder=library_responder())
