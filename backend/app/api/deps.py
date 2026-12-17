"""Dependency injection: LLM factory, rate limiter, library loader.

Tests call `set_llm_factory` to install the MockLLM; production uses
`default_llm()` which selects real-or-mock based on env.
"""
from __future__ import annotations

import os
from collections.abc import Callable

from ..ai.llm import LLM, default_llm

_llm_factory: Callable[[], LLM] = default_llm


def set_llm_factory(factory: Callable[[], LLM]) -> None:
    """Install a custom LLM factory.  Tests use this to inject MockLLM."""
    global _llm_factory
    _llm_factory = factory


def reset_llm_factory() -> None:
    global _llm_factory
    _llm_factory = default_llm


def get_llm() -> LLM:
    """FastAPI dependency."""
    return _llm_factory()


def llm_mode() -> tuple[str, str]:
    """Return (mode, model_name) where mode is 'real' or 'mock'."""
    key = os.getenv("OPENAI_API_KEY", "")
    if key and key != "changeme":
        return "real", os.getenv("OPENAI_MODEL", "llama-3.3-70b-versatile")
    return "mock", "mock-llm"
