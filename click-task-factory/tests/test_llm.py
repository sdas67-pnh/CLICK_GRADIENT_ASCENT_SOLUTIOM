"""Offline tests for factory.llm using a fake provider."""

from __future__ import annotations

import json

import pytest

from factory import llm

REAL_DISPATCH = llm._provider_call  # captured at import, before the autouse fixture swaps it out


class FakeProvider:
    """Returns scripted responses or raises scripted errors, and counts calls."""

    def __init__(self, *script):
        self.script = list(script) or [llm.Response("hello", 100, 50)]
        self.calls = []

    def __call__(self, model, system, prompt, temperature, max_tokens, reasoning_effort):
        self.calls.append({"model": model, "prompt": prompt, "effort": reasoning_effort})
        item = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def fake(monkeypatch):
    def install(*script):
        f = FakeProvider(*script)
        monkeypatch.setattr(llm, "_provider_call", f)
        return f
    return install


def test_second_identical_call_comes_from_cache(fake):
    f = fake()
    assert llm.call("hi", stage="spec") == "hello"
    assert llm.call("hi", stage="spec") == "hello"
    assert len(f.calls) == 1
    assert llm.usage()["calls"] == 1


def test_openai_models_route_to_openai(monkeypatch):
    seen = {}

    def fake_openai(model, system, prompt, temperature, max_tokens, effort):
        seen["model"] = model
        return llm.Response("hi", 5, 2)

    monkeypatch.setattr(llm, "_openai_call", fake_openai)
    assert REAL_DISPATCH("openai/gpt-5.4-mini", "", "p", 0.0, 10, None).text == "hi"
    assert seen["model"] == "openai/gpt-5.4-mini"


def test_unpriced_openai_model_uses_expensive_fallback():
    assert llm.cost_usd("openai/some-new-model", 1_000_000, 0) == llm.FALLBACK_PRICE[0]


def test_cache_stats_count_hits_and_savings(fake):
    fake(llm.Response("x", 1_000_000, 0))
    llm.call("p", model="google/gemini-3.8-flash")       # miss, costs $0.75
    llm.call("p", model="google/gemini-3.8-flash")       # hit
    llm.call("p", model="google/gemini-3.8-flash")       # hit
    assert llm.cache_stats() == {"hits": 2, "misses": 1, "saved_usd": pytest.approx(1.5), "fallbacks": 0, "replay_repair_matches": 0, "retries": 0}
    llm.reset_cache_stats()
    assert llm.cache_stats() == {"hits": 0, "misses": 0, "saved_usd": 0.0, "fallbacks": 0, "replay_repair_matches": 0, "retries": 0}


def test_truncated_reply_is_never_a_cache_hit(fake):
    fake(llm.Response("partial", 10, 10, finish_reason="length"))
    for _ in range(2):
        with pytest.raises(llm.Truncated):
            llm.call("p")
    assert llm.cache_stats()["hits"] == 0 and llm.cache_stats()["misses"] == 2


def test_different_prompt_is_a_new_call(fake):
    f = fake()
    llm.call("a")
    llm.call("b")
    assert len(f.calls) == 2


def test_replay_raises_when_not_cached(monkeypatch):
    monkeypatch.setenv("FACTORY_REPLAY", "1")
    with pytest.raises(llm.NotInCache):
        llm.call("never seen")


def test_replay_serves_cached_answer(fake, monkeypatch):
    fake()
    llm.call("hi")
    monkeypatch.setattr(llm, "_provider_call", FakeProvider(AssertionError("must not call")))
    monkeypatch.setenv("FACTORY_REPLAY", "1")
    assert llm.call("hi") == "hello"


def test_ledger_records_cost(fake):
    fake(llm.Response("x", 1_000_000, 1_000_000))
    llm.call("p", model="google/gemini-3.8-flash", stage="solution")
    assert llm.spent_usd() == pytest.approx(0.75 + 3.75)
    rep = llm.spend_report()
    assert rep["by_stage"]["solution"]["calls"] == 1
    assert rep["by_model"]["google/gemini-3.8-flash"]["usd"] == pytest.approx(4.5)


def test_budget_blocks_before_calling(fake, monkeypatch):
    f = fake()
    monkeypatch.setenv("FACTORY_BUDGET_USD", "0.0001")
    with pytest.raises(llm.BudgetExceeded):
        llm.call("p", max_tokens=8000)
    assert f.calls == []


def test_token_budget_blocks(fake, monkeypatch):
    f = fake()
    monkeypatch.setenv("FACTORY_TOKEN_BUDGET", "100")
    with pytest.raises(llm.BudgetExceeded):
        llm.call("p", max_tokens=8000)
    assert f.calls == []


def test_truncated_not_cached_but_billed(fake):
    fake(llm.Response("partial", 10, 8000, finish_reason="length"))
    with pytest.raises(llm.Truncated):
        llm.call("p")
    assert list(llm.cache_dir().glob("*.json")) == []
    rows = llm._read_ledger()
    assert len(rows) == 1 and rows[0]["truncated"] is True


def test_truncated_partial_reply_is_saved_but_never_served(fake):
    f = fake(llm.Response("partial text", 10, 8000, finish_reason="length"))
    with pytest.raises(llm.Truncated, match="partial reply saved"):
        llm.call("p")
    (dump,) = (llm.cache_dir() / "truncated").glob("*.txt")
    assert dump.read_text(encoding="utf-8") == "partial text"
    with pytest.raises(llm.Truncated):  # not served from the cache: it calls the provider again
        llm.call("p")
    assert len(f.calls) == 2


def test_402_becomes_tier_locked(fake):
    fake(llm.ProviderHTTPError(402))
    with pytest.raises(llm.TierLocked):
        llm.call("p")


def test_429_is_retried(fake):
    f = fake(llm.ProviderHTTPError(429), llm.ProviderHTTPError(503), llm.Response("ok", 1, 1))
    assert llm.call("p") == "ok"
    assert len(f.calls) == 3


def test_retries_give_up_after_max_attempts(fake):
    f = fake(llm.ProviderHTTPError(429))
    with pytest.raises(llm.ProviderHTTPError):
        llm.call("p")
    assert len(f.calls) == llm.MAX_ATTEMPTS


def test_400_with_reasoning_effort_retries_without_it(fake, monkeypatch):
    monkeypatch.setenv("FACTORY_REASONING_EFFORT", "high")
    f = fake(llm.ProviderHTTPError(400), llm.Response("ok", 1, 1))
    assert llm.call("p") == "ok"
    assert [c["effort"] for c in f.calls] == ["high", None]


def test_400_without_effort_is_not_retried(fake):
    f = fake(llm.ProviderHTTPError(400))
    with pytest.raises(llm.ProviderHTTPError):
        llm.call("p")
    assert len(f.calls) == 1


def test_unknown_model_uses_expensive_fallback():
    assert llm.cost_usd("someone/unknown", 1_000_000, 0) == pytest.approx(5.0)
    assert llm.cost_usd("someone/unknown", 0, 1_000_000) == pytest.approx(25.0)


def test_listed_free_model_costs_zero():
    assert llm.cost_usd("perplexity/deepseek-v4.1-flash", 1_000_000, 1_000_000, 500_000) == 0.0


def test_cached_tokens_bill_at_cache_rate():
    # 1M in, of which 400k cached, on gemini-3.8-flash
    assert llm.cost_usd("google/gemini-3.8-flash", 1_000_000, 0, 400_000) == pytest.approx(0.6 * 0.75 + 0.4 * 0.075)


def test_model_for_stage_override(monkeypatch):
    assert llm.model_for("solution") == llm.DEFAULT_MODEL
    monkeypatch.setenv("FACTORY_MODEL_SOLUTION", "perplexity/deepseek-v4-pro-0813")
    assert llm.model_for("solution") == "perplexity/deepseek-v4-pro-0813"


def test_cache_file_keeps_prompt_for_audit(fake):
    fake()
    llm.call("the spec text", system="sys", stage="tests")
    (path,) = llm.cache_dir().glob("*.json")
    rec = json.loads(path.read_text(encoding="utf-8"))
    assert rec["prompt"] == "the spec text" and rec["system"] == "sys" and rec["stage"] == "tests"


def test_corrupt_ledger_refuses_to_spend(fake):
    fake()
    llm.cache_dir().mkdir(parents=True)
    (llm.cache_dir() / "ledger.jsonl").write_text("{not json\n", encoding="utf-8")
    with pytest.raises(llm.LLMError):
        llm.call("p")


def test_unknown_provider_rejected(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "nope")
    with pytest.raises(llm.LLMError, match="unknown LLM_PROVIDER"):
        REAL_DISPATCH("m", "", "p", 0.0, 10, None)


def test_missing_key_is_a_clear_error_without_network():
    with pytest.raises(llm.LLMError):
        REAL_DISPATCH("m", "", "p", 0.0, 10, None)  # no PERPLEXITY_API_KEY (or no openai package)


# ----------------------------------------------------------------------------- main model + backup

def _provider(monkeypatch, fail_models, exc):
    calls = []

    def provider(model, system, prompt, temperature, max_tokens, effort):
        calls.append(model)
        if model in fail_models:
            raise exc
        return llm.Response(f"from {model}", 10, 5)

    monkeypatch.setattr(llm, "_provider_call", provider)
    return calls


def test_main_model_is_openai_luna_with_perplexity_backup(monkeypatch):
    monkeypatch.delenv("FACTORY_FALLBACK_MODEL")
    assert llm.DEFAULT_MODEL == "openai/gpt-6-luna" and llm.model_for("spec") == "openai/gpt-6-luna"
    assert llm.backup_model(llm.DEFAULT_MODEL) == "google/gemini-3.8-flash"
    assert llm.backup_model("google/gemini-3.8-flash") is None          # never back up to itself
    monkeypatch.setenv("FACTORY_FALLBACK_MODEL", "none")
    assert llm.backup_model(llm.DEFAULT_MODEL) is None


@pytest.mark.parametrize("exc", [llm.ProviderUnavailable("no key"), llm.ProviderHTTPError(503), llm.ProviderHTTPError(402)])
def test_outage_falls_back_to_backup(monkeypatch, exc):
    monkeypatch.delenv("FACTORY_FALLBACK_MODEL")
    calls = _provider(monkeypatch, {"openai/gpt-6-luna"}, exc)
    assert llm.call("p") == "from google/gemini-3.8-flash"
    assert calls[-1] == "google/gemini-3.8-flash" and llm.cache_stats()["fallbacks"] == 1
    assert [r["model"] for r in llm._read_ledger()] == ["google/gemini-3.8-flash"]


def test_backup_answer_is_reused_from_cache_and_in_replay(monkeypatch):
    monkeypatch.delenv("FACTORY_FALLBACK_MODEL")
    calls = _provider(monkeypatch, {"openai/gpt-6-luna"}, llm.ProviderHTTPError(500))
    llm.call("p")
    n = len(calls)
    assert llm.call("p") == "from google/gemini-3.8-flash" and len(calls) == n   # no new provider call
    monkeypatch.setenv("FACTORY_REPLAY", "1")
    assert llm.call("p") == "from google/gemini-3.8-flash"


def test_bad_request_fails_over_but_truncation_does_not(monkeypatch):
    monkeypatch.delenv("FACTORY_FALLBACK_MODEL")
    # A 400 from the main provider (e.g. a parameter it rejects) is a provider problem: use the backup.
    _provider(monkeypatch, {"openai/gpt-6-luna"}, llm.ProviderHTTPError(400))
    assert llm.call("p") == "from google/gemini-3.8-flash"
    # A cut-off reply is billed and means max_tokens or the prompt needs fixing: no failover.
    monkeypatch.setattr(llm, "_provider_call", lambda *a: llm.Response("cut", 10, 10, finish_reason="length"))
    with pytest.raises(llm.Truncated):
        llm.call("q")
    assert llm.cache_stats()["fallbacks"] == 1


def test_both_down_raises_the_backup_error(monkeypatch):
    monkeypatch.delenv("FACTORY_FALLBACK_MODEL")
    _provider(monkeypatch, {"openai/gpt-6-luna", "google/gemini-3.8-flash"}, llm.ProviderHTTPError(503))
    with pytest.raises(llm.ProviderHTTPError):
        llm.call("p")


# ---- replay of repair calls (2026-12-04): problem text from local runs is noisy between runs

def test_stable_text_masks_run_to_run_noise():
    a = r"1 failed in 6.68s | C:\Users\x\AppData\Local\Temp\factory-solution-lcdchzru\example_1.py at 0x000001B399928AB0"
    b = r"1 failed in 5.06s | C:\Users\x\AppData\Local\Temp\factory-solution-8dnp_k3q\example_1.py at 0x000002C411110CD0"
    assert llm.stable_text(a) == llm.stable_text(b)
    assert llm.stable_text("count 4 exceeds maximum 3") == "count 4 exceeds maximum 3"


def _repair(problem: str) -> str:
    return "BASE PROMPT\n\n# Your previous attempt\n\nREPLY 1" + llm.PROBLEMS_MARKER + "- " + problem


def test_replay_matches_repair_call_whose_problem_text_changed(fake, monkeypatch):
    fake(llm.Response("FIXED", 10, 5))
    llm.call(_repair("suite failed in 6.68s"), stage="solution")          # paid run, noisy text cached
    monkeypatch.setattr(llm, "_provider_call", FakeProvider(AssertionError("must not call")))
    monkeypatch.setenv("FACTORY_REPLAY", "1")
    assert llm.call(_repair("suite failed in 5.06s"), stage="solution") == "FIXED"
    assert llm.cache_stats()["replay_repair_matches"] == 1


def test_replay_repair_match_needs_same_previous_reply(fake, monkeypatch):
    fake(llm.Response("FIXED", 10, 5))
    llm.call(_repair("x"), stage="solution")
    monkeypatch.setenv("FACTORY_REPLAY", "1")
    other = "BASE PROMPT\n\n# Your previous attempt\n\nREPLY 2" + llm.PROBLEMS_MARKER + "- x"
    with pytest.raises(llm.NotInCache):
        llm.call(other, stage="solution")


def test_replay_repair_match_not_used_for_plain_prompts(fake, monkeypatch):
    fake()
    llm.call("hello there", stage="spec")
    monkeypatch.setenv("FACTORY_REPLAY", "1")
    with pytest.raises(llm.NotInCache):
        llm.call("hello there!", stage="spec")


def test_replay_repair_match_ambiguous_is_a_miss(fake, monkeypatch):
    fake(llm.Response("A", 1, 1), llm.Response("B", 1, 1))
    llm.call(_repair("one"), stage="solution")
    llm.call(_repair("two"), stage="solution")
    monkeypatch.setenv("FACTORY_REPLAY", "1")
    with pytest.raises(llm.NotInCache):
        llm.call(_repair("three"), stage="solution")


def test_concurrent_calls_cannot_both_spend_same_budget(monkeypatch):
    import threading
    from concurrent.futures import ThreadPoolExecutor
    entered = threading.Event()
    release = threading.Event()
    calls = []
    def provider(*args):
        calls.append(1)
        entered.set()
        assert release.wait(5)
        return llm.Response("ok", 0, 600000)
    monkeypatch.setattr(llm, "_provider_call", provider)
    monkeypatch.setitem(llm.PRICES, "test-model", (0, 1, 0))
    monkeypatch.setenv("FACTORY_BUDGET_USD", "1")
    monkeypatch.setenv("FACTORY_TOKEN_BUDGET", "2000000")
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(llm.call, "one", model="test-model", max_tokens=600000)
        assert entered.wait(5)
        second = pool.submit(llm.call, "two", model="test-model", max_tokens=600000)
        release.set()
        assert first.result(timeout=5) == "ok"
        with pytest.raises(llm.BudgetExceeded):
            second.result(timeout=5)
    assert len(calls) == 1 and llm.spent_usd() == pytest.approx(0.6)
