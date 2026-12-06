
"""Test isolation: every test gets its own cache dir, clean env vars, and NO real provider."""

from __future__ import annotations

import pytest

from factory import llm

_ENV = ["FACTORY_REPLAY", "FACTORY_BUDGET_USD", "FACTORY_TOKEN_BUDGET", "FACTORY_REASONING_EFFORT",
        "LLM_PROVIDER", "PERPLEXITY_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"] + [f"FACTORY_MODEL_{s.upper()}" for s in llm.STAGES]


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    for name in _ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FACTORY_CACHE", str(tmp_path / "cache"))
    monkeypatch.setenv("FACTORY_FALLBACK_MODEL", "none")  # tests that want the backup turn it on themselves
    monkeypatch.setattr(llm, "_sleep", lambda s: None)
    llm.reset_cache_stats()

    def _no_network(*a, **k):
        raise AssertionError("a test tried to reach a real LLM provider")

    monkeypatch.setattr(llm, "_provider_call", _no_network)
