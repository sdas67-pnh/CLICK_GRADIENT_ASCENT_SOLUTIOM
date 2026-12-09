"""The only door to an LLM.

Every pipeline stage calls `call(prompt, stage=...)`. No other module imports an LLM SDK.

What this wrapper guarantees:
- Cache: each response is stored in cache/<sha256>.json; an identical call is free.
- Replay: FACTORY_REPLAY=1 answers only from the cache and raises NotInCache otherwise (no key needed).
- Ledger: every paid call appends a row to cache/ledger.jsonl, so spend survives restarts.
- Budget: calls sharing a cache serialize checks against estimated usage and configured rates.
  Provider billing for lost responses or changed rates can exceed those estimates.
- Truncation: a response cut off at max_tokens raises Truncated and is not cached. Its tokens were
  still billed by the provider, so they ARE written to the ledger (flagged truncated) to keep the
  spend total honest.
- 402 becomes TierLocked. 429/5xx/network errors are retried with backoff (4 attempts in total).
- Unknown models are priced at a deliberately high fallback rate.
- API keys are never printed or logged.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

# Main model: OpenAI gpt-6-luna (cheapest that passed the spec test on 2026-12-03).
# Backup: Perplexity Gemini, used automatically when OpenAI is unavailable (see call()).
DEFAULT_MODEL = "openai/gpt-6-luna"
BACKUP_MODEL = "google/gemini-3.8-flash"
STAGES = ("ideator", "reader", "spec", "solution", "tests", "repair", "default")
PERPLEXITY_BASE_URL = "https://api.perplexity.ai/orchestrator/v1"

# USD per 1M tokens: (input, output, cache read). Copied from the account's models page (screenshots).
# Re-check before the final run. Never edit these to make a run fit the budget.
PRICES: dict[str, tuple[float, float, float]] = {
    "google/gemini-3.8-flash": (0.75, 3.75, 0.075),
    "google/gemini-3.7-flash": (0.75, 3.75, 0.075),
    "google/gemini-3.1-flash-lite": (0.25, 1.50, 0.025),
    "google/gemini-3.5-flash-lite": (0.30, 2.50, 0.03),
    "perplexity/deepseek-v4-pro-0813": (1.32, 3.96, 0.044),
    "perplexity/deepseek-v4.1-flash": (0.0, 0.0, 0.0),  # listed as $0 by /models on 2026-12-01; confirm with a live call
    "perplexity/glm-5.3": (1.40, 4.40, 0.26),
    "perplexity/glm-5.3-flash": (0.15, 0.50, 0.03),
    "perplexity/nemotron-3.5-super-120b-a12b": (0.20, 0.50, 0.04),
    "perplexity/kimi-k3": (3.00, 15.00, 0.30),
    "perplexity/sonar": (0.25, 2.50, 0.0625),
    # OpenAI direct (pricing page pasted by the user on 2026-12-03). (input, output, cached input).
    # gpt-5.5-pro / gpt-5.4-pro list no cached rate: the input rate is used so it is never undercounted.
    "openai/gpt-6.2-astra": (4.00, 20.00, 0.20),
    "openai/gpt-6.2-sol": (1.00, 5.00, 0.05),
    "openai/gpt-6-astra": (5.00, 25.00, 0.50),
    "openai/gpt-6.1-sol": (1.00, 5.00, 0.05),
    "openai/gpt-6.1-terra": (0.50, 2.50, 0.025),
    "openai/gpt-6-luna": (0.05, 0.25, 0.005),
    "openai/gpt-6-sol": (1.00, 5.00, 0.10),
    "openai/gpt-5.6-sol": (2.50, 15.00, 0.25),
    "openai/gpt-5.6-terra": (1.00, 6.00, 0.10),
    "openai/gpt-5.6-luna": (0.10, 0.60, 0.01),
    "openai/gpt-5.5": (2.50, 15.00, 0.25),
    "openai/gpt-5.5-pro": (15.00, 90.00, 15.00),
    "openai/gpt-5.4": (1.25, 7.50, 0.13),
    "openai/gpt-5.4-pro": (15.00, 90.00, 15.00),
    # openai/gpt-5.4-mini: not on the pasted page, so it stays on FALLBACK_PRICE (overestimate).
}
FALLBACK_PRICE = (5.0, 25.0, 5.0)  # unlisted model: assume expensive so it can never sneak past the cap

RETRY_STATUSES = {0, 429, 500, 502, 503, 504}  # 0 = network/connection error
MAX_ATTEMPTS = 4


# ----------------------------------------------------------------------------- errors

class LLMError(Exception):
    """Base class for wrapper errors."""


class BudgetExceeded(LLMError):
    """The dollar or token cap would be exceeded by this call."""


class NotInCache(LLMError):
    """Replay mode is on and this exact call has no cached response."""


class TierLocked(LLMError):
    """HTTP 402: the model needs a higher provider usage tier."""


class Truncated(LLMError):
    """The model stopped at max_tokens; the answer is incomplete and was not cached."""


class ProviderUnavailable(LLMError):
    """The provider cannot be used at all here (missing API key or SDK package)."""


class ProviderHTTPError(LLMError):
    """An HTTP error from the provider, normalised to a status code (0 = network error)."""

    def __init__(self, status: int, message: str = "") -> None:
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


@dataclass
class Response:
    text: str
    tokens_in: int          # total prompt tokens, including cached ones
    tokens_out: int         # completion tokens, including reasoning tokens
    tokens_cached: int = 0  # prompt tokens served from the provider's cache
    finish_reason: str = "stop"  # "length" means truncated


# ----------------------------------------------------------------------------- config

def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    return float(raw) if raw else default


def cache_dir() -> Path:
    return Path(os.environ.get("FACTORY_CACHE", "cache"))


def _ledger_path() -> Path:
    return cache_dir() / "ledger.jsonl"


def replay_mode() -> bool:
    return os.environ.get("FACTORY_REPLAY", "").strip().lower() in {"1", "true", "yes"}


def model_for(stage: str) -> str:
    """Model for a stage: FACTORY_MODEL_<STAGE> if set, else the default model."""
    override = os.environ.get(f"FACTORY_MODEL_{stage.upper()}", "").strip()
    return override or DEFAULT_MODEL


def cost_usd(model: str, tokens_in: int, tokens_out: int, tokens_cached: int = 0) -> float:
    """Dollar cost. tokens_in includes tokens_cached; cached tokens bill at the cache-read rate."""
    p_in, p_out, p_cache = PRICES.get(model, FALLBACK_PRICE)
    cached = min(max(tokens_cached, 0), max(tokens_in, 0))
    fresh = max(tokens_in, 0) - cached
    return (fresh * p_in + cached * p_cache + max(tokens_out, 0) * p_out) / 1_000_000


def cache_key(model: str, system: str, prompt: str, temperature: float) -> str:
    blob = json.dumps([model, system, prompt, float(temperature)], ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------- ledger

def _read_ledger() -> list[dict]:
    path = _ledger_path()
    if not path.exists():
        return []
    rows = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as e:
            # Skipping a row would undercount spend, so refuse instead.
            raise LLMError(f"ledger line {n} is corrupt; fix {path} before spending more") from e
    return rows


def _append_ledger(row: dict) -> None:
    path = _ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row) + "\n")


def spent_usd() -> float:
    return sum(float(r.get("usd", 0.0)) for r in _read_ledger())


def usage() -> dict:
    rows = _read_ledger()
    return {
        "in": sum(int(r.get("tokens_in", 0)) for r in rows),
        "out": sum(int(r.get("tokens_out", 0)) for r in rows),
        "usd": round(sum(float(r.get("usd", 0.0)) for r in rows), 6),
        "calls": len(rows),
    }


def spend_report() -> dict:
    def bucket() -> dict:
        return {"calls": 0, "tokens_in": 0, "tokens_out": 0, "usd": 0.0}

    by_stage: dict[str, dict] = {}
    by_model: dict[str, dict] = {}
    for r in _read_ledger():
        for table, key in ((by_stage, r.get("stage", "?")), (by_model, r.get("model", "?"))):
            b = table.setdefault(key, bucket())
            b["calls"] += 1
            b["tokens_in"] += int(r.get("tokens_in", 0))
            b["tokens_out"] += int(r.get("tokens_out", 0))
            b["usd"] += float(r.get("usd", 0.0))
    for table in (by_stage, by_model):
        for b in table.values():
            b["usd"] = round(b["usd"], 6)
    return {"by_stage": by_stage, "by_model": by_model, "total_usd": round(spent_usd(), 6)}


# ----------------------------------------------------------------------------- budget

def _estimate_tokens(text: str) -> int:
    """Upper estimate based on UTF-8 bytes plus message framing allowance."""
    return len(text.encode("utf-8")) + 1024


def _check_budget(model: str, text: str, max_tokens: int) -> None:
    est_in = _estimate_tokens(text)
    worst = cost_usd(model, est_in, max_tokens)
    cap = _env_float("FACTORY_BUDGET_USD", 8.0)
    spent = spent_usd()
    if spent + worst > cap:
        raise BudgetExceeded(
            f"spent ${spent:.4f} + worst case ${worst:.4f} for this call would exceed FACTORY_BUDGET_USD=${cap:.2f}"
        )
    tok_cap = int(_env_float("FACTORY_TOKEN_BUDGET", 2_000_000))
    u = usage()
    if u["in"] + u["out"] + est_in + max_tokens > tok_cap:
        raise BudgetExceeded(f"token use {u['in'] + u['out']} + this call would exceed FACTORY_TOKEN_BUDGET={tok_cap}")


# ----------------------------------------------------------------------------- providers

def _perplexity_call(model: str, system: str, prompt: str, temperature: float, max_tokens: int,
                     reasoning_effort: str | None) -> Response:
    try:
        from openai import APIConnectionError, APIStatusError, OpenAI
    except ImportError as e:
        raise ProviderUnavailable("the 'openai' package is not installed (pip install openai)") from e
    key = os.environ.get("PERPLEXITY_API_KEY", "").strip()
    if not key:
        raise ProviderUnavailable("PERPLEXITY_API_KEY is not set (put it in .env)")

    client = OpenAI(api_key=key, base_url=PERPLEXITY_BASE_URL, max_retries=0, timeout=300)
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    kwargs: dict = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if reasoning_effort:
        kwargs["extra_body"] = {"reasoning_effort": reasoning_effort}
    try:
        r = client.chat.completions.create(**kwargs)
    except APIStatusError as e:
        raise ProviderHTTPError(e.status_code, type(e).__name__) from None
    except APIConnectionError as e:
        raise ProviderHTTPError(0, type(e).__name__) from None

    choice = r.choices[0]
    u = r.usage
    details = getattr(u, "prompt_tokens_details", None)
    return Response(
        text=choice.message.content or "",
        tokens_in=int(getattr(u, "prompt_tokens", 0) or 0),
        tokens_out=int(getattr(u, "completion_tokens", 0) or 0),
        tokens_cached=int(getattr(details, "cached_tokens", 0) or 0),
        finish_reason=choice.finish_reason or "stop",
    )


def _anthropic_call(model: str, system: str, prompt: str, temperature: float, max_tokens: int,
                    reasoning_effort: str | None) -> Response:
    """Direct Anthropic API. Only usable if someone has an Anthropic key (the team currently does not)."""
    try:
        import anthropic
    except ImportError as e:
        raise ProviderUnavailable("the 'anthropic' package is not installed") from e
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise ProviderUnavailable("ANTHROPIC_API_KEY is not set")

    client = anthropic.Anthropic(api_key=key, max_retries=0)
    kwargs: dict = {"model": model, "max_tokens": max_tokens, "temperature": temperature,
                    "messages": [{"role": "user", "content": prompt}]}
    if system:
        kwargs["system"] = system
    try:
        r = client.messages.create(**kwargs)
    except anthropic.APIStatusError as e:
        raise ProviderHTTPError(e.status_code, type(e).__name__) from None
    except anthropic.APIConnectionError as e:
        raise ProviderHTTPError(0, type(e).__name__) from None

    text = "".join(getattr(b, "text", "") for b in r.content)
    cached = int(getattr(r.usage, "cache_read_input_tokens", 0) or 0)
    return Response(
        text=text,
        tokens_in=int(r.usage.input_tokens) + cached,  # Anthropic reports cached reads separately
        tokens_out=int(r.usage.output_tokens),
        tokens_cached=cached,
        finish_reason="length" if r.stop_reason == "max_tokens" else "stop",
    )


OPENAI_PREFIX = "openai/"


def _openai_call(model: str, system: str, prompt: str, temperature: float, max_tokens: int,
                 reasoning_effort: str | None) -> Response:
    """Direct OpenAI API, used for model ids that start with 'openai/' (e.g. openai/gpt-5.4-mini).

    GPT-5 models are reasoning models: they take max_completion_tokens (which includes hidden
    reasoning) and reject a non-default temperature, so temperature is not sent. It still forms part
    of the cache key, so cached answers stay separate per setting.
    """
    try:
        from openai import APIConnectionError, APIStatusError, OpenAI
    except ImportError as e:
        raise ProviderUnavailable("the 'openai' package is not installed (pip install openai)") from e
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        raise ProviderUnavailable("OPENAI_API_KEY is not set (put it in .env)")

    client = OpenAI(api_key=key, max_retries=0, timeout=300)
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    kwargs: dict = {"model": model[len(OPENAI_PREFIX):], "messages": messages, "max_completion_tokens": max_tokens}
    if reasoning_effort:
        kwargs["reasoning_effort"] = reasoning_effort
    try:
        r = client.chat.completions.create(**kwargs)
    except APIStatusError as e:
        raise ProviderHTTPError(e.status_code, type(e).__name__) from None
    except APIConnectionError as e:
        raise ProviderHTTPError(0, type(e).__name__) from None

    choice = r.choices[0]
    u = r.usage
    details = getattr(u, "prompt_tokens_details", None)
    return Response(
        text=choice.message.content or "",
        tokens_in=int(getattr(u, "prompt_tokens", 0) or 0),
        tokens_out=int(getattr(u, "completion_tokens", 0) or 0),
        tokens_cached=int(getattr(details, "cached_tokens", 0) or 0),
        finish_reason=choice.finish_reason or "stop",
    )


def _provider_call(model: str, system: str, prompt: str, temperature: float, max_tokens: int,
                   reasoning_effort: str | None) -> Response:
    """Dispatch: 'openai/...' models go to OpenAI directly; everything else follows LLM_PROVIDER.
    Tests replace this function with a fake."""
    if model.startswith(OPENAI_PREFIX):
        return _openai_call(model, system, prompt, temperature, max_tokens, reasoning_effort)
    provider = os.environ.get("LLM_PROVIDER", "perplexity").strip().lower()
    if provider == "perplexity":
        return _perplexity_call(model, system, prompt, temperature, max_tokens, reasoning_effort)
    if provider == "anthropic":
        return _anthropic_call(model, system, prompt, temperature, max_tokens, reasoning_effort)
    raise LLMError(f"unknown LLM_PROVIDER {provider!r} (use 'perplexity' or 'anthropic')")


_sleep = time.sleep  # replaced in tests


def _call_with_retries(model: str, system: str, prompt: str, temperature: float, max_tokens: int) -> Response:
    effort = os.environ.get("FACTORY_REASONING_EFFORT", "").strip() or None
    attempt = 0
    while True:
        attempt += 1
        try:
            return _provider_call(model, system, prompt, temperature, max_tokens, effort)
        except ProviderHTTPError as e:
            if e.status == 402:
                raise TierLocked(f"model {model!r} is locked for this account's usage tier (HTTP 402)") from None
            if e.status == 400 and effort:
                effort = None  # reasoning_effort values are unverified; retry once without it
                continue
            if e.status in RETRY_STATUSES and attempt < MAX_ATTEMPTS:
                _stats["retries"] = _stats.get("retries", 0) + 1
                _last_call["retries"] = _last_call.get("retries", 0) + 1
                print(f"[llm] {model}: HTTP {e.status}, retry {attempt}/{MAX_ATTEMPTS - 1} in {2 ** attempt}s",
                      file=sys.stderr)
                _sleep(2 ** attempt)
                continue
            raise


# ----------------------------------------------------------------------------- public API

_stats = {"hits": 0, "misses": 0, "saved_usd": 0.0, "fallbacks": 0}
_last_call: dict = {}   # per paid call: retries (written to the ledger row)


def cache_stats() -> dict:
    """Cache use in this process: hits (answered from disk), misses (sent to the provider), the
    dollars the hits saved (each hit's original recorded cost), and how often the backup model answered."""
    return {"hits": _stats["hits"], "misses": _stats["misses"], "saved_usd": round(_stats["saved_usd"], 6),
            "fallbacks": _stats["fallbacks"], "replay_repair_matches": _stats.get("replay_repair_matches", 0),
            "retries": _stats.get("retries", 0)}


def reset_cache_stats() -> None:
    _stats.update(hits=0, misses=0, saved_usd=0.0, fallbacks=0, replay_repair_matches=0, retries=0)


def backup_model(model: str) -> str | None:
    """The model to use when `model`'s provider is unavailable: FACTORY_FALLBACK_MODEL, default
    BACKUP_MODEL (Perplexity). 'none' turns the backup off. Never the same model as the primary."""
    raw = os.environ.get("FACTORY_FALLBACK_MODEL", "").strip()
    backup = raw or BACKUP_MODEL
    if backup.lower() in {"none", "off", "0"} or backup == model:
        return None
    return backup


def _cached(model: str, system: str, prompt: str, temperature: float) -> str | None:
    path = cache_dir() / f"{cache_key(model, system, prompt, temperature)}.json"
    if not path.exists():
        return None
    record = json.loads(path.read_text(encoding="utf-8"))
    _stats["hits"] += 1
    _stats["saved_usd"] += float(record.get("usage", {}).get("usd", 0.0))
    return record["text"]


# ----------------------------------------------------------------------------- replay of repair calls

PROBLEMS_MARKER = "\n\n# Problems found\n\n"

_VOLATILE = [
    (re.compile(r"\bin \d+(?:\.\d+)?s\b"), "in <time>s"),                       # pytest "in 6.68s"
    (re.compile(r"(?:factory-[a-z]+-|pytest-of-|tmp)[A-Za-z0-9_]{6,}"), "<tmp>"),  # temp dir names
    (re.compile(r"0x[0-9A-Fa-f]{6,}"), "0x<addr>"),                             # object addresses
]


def stable_text(text: str) -> str:
    """Mask run-to-run noise (timings, temp folder names, memory addresses) in tool output that goes into
    a repair prompt, so the same failure gives the same prompt and the same cache key (2026-12-04 fix)."""
    for rx, repl in _VOLATILE:
        text = rx.sub(repl, text)
    return text


def _replay_repair_match(model: str, system: str, prompt: str, temperature: float) -> str | None:
    """Replay only: a repair prompt is base prompt + previous reply + PROBLEMS_MARKER + problems found by running
    code locally. Older cache entries were keyed with raw (noisy) problem text, so the exact key never repeats.
    Match on everything before the marker (which includes the previous reply) plus model/system/temperature.
    Returns the cached text only if exactly one entry matches; otherwise None."""
    if PROBLEMS_MARKER not in prompt:
        return None
    head = prompt.split(PROBLEMS_MARKER, 1)[0]
    hits = []
    for path in cache_dir().glob("*.json"):
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        p = rec.get("prompt", "")
        if (rec.get("model") == model and rec.get("system") == system
                and float(rec.get("temperature", 0.0)) == float(temperature)
                and PROBLEMS_MARKER in p and p.split(PROBLEMS_MARKER, 1)[0] == head):
            hits.append(rec)
    if len(hits) > 1:   # prefer the one whose problems match after masking noise
        same = [r for r in hits if stable_text(r["prompt"]) == stable_text(prompt)]
        hits = same if len(same) == 1 else hits
    if len(hits) != 1:
        return None
    rec = hits[0]
    _stats["hits"] += 1
    _stats["replay_repair_matches"] = _stats.get("replay_repair_matches", 0) + 1
    _stats["saved_usd"] += float(rec.get("usage", {}).get("usd", 0.0))
    print("[llm] replay: repair call matched on the prompt before '# Problems found' "
          "(problem text differs only by run-to-run noise)", file=sys.stderr)
    return rec["text"]


def call(prompt: str, *, model: str | None = None, stage: str = "default", system: str = "",
         temperature: float = 0.0, max_tokens: int = 8000) -> str:
    """Return the model's text for this prompt, from the cache when possible.

    If the primary model's provider is unavailable (missing key, 402 tier lock, or HTTP/network errors
    that survive the retries), the same prompt goes once to the backup model. A cut-off reply
    (Truncated) and a budget stop are NOT failed over: both are signals to fix, not outages.
    """
    model = model or model_for(stage)
    backup = backup_model(model)

    for m in (model, backup):
        if m and (text := _cached(m, system, prompt, temperature)) is not None:
            return text
    if replay_mode():
        for m in (model, backup):
            if m and (text := _replay_repair_match(m, system, prompt, temperature)) is not None:
                return text
        key = cache_key(model, system, prompt, temperature)
        raise NotInCache(f"replay mode: no cached response for stage={stage} model={model} key={key[:12]}")

    try:
        return _paid_call(model, prompt, stage, system, temperature, max_tokens)
    except (ProviderUnavailable, TierLocked, ProviderHTTPError) as e:
        if not backup:
            raise
        _stats["fallbacks"] += 1
        print(f"[llm] {model} unavailable ({type(e).__name__}: {e}); using backup {backup}", file=sys.stderr)
        return _paid_call(backup, prompt, stage, system, temperature, max_tokens)


def _paid_call(model: str, prompt: str, stage: str, system: str, temperature: float, max_tokens: int) -> str:
    # Hold the lock through provider completion and ledger append. All processes using
    # this cache share the same cap, and a waiting duplicate can reuse the result.
    from filelock import FileLock
    cache_dir().mkdir(parents=True, exist_ok=True)
    with FileLock(str(cache_dir() / ".budget.lock")):
        cached = _cached(model, system, prompt, temperature)
        if cached is not None:
            return cached
        return _paid_call_locked(model, prompt, stage, system, temperature, max_tokens)


def _paid_call_locked(model: str, prompt: str, stage: str, system: str, temperature: float, max_tokens: int) -> str:
    key = cache_key(model, system, prompt, temperature)
    path = cache_dir() / f"{key}.json"
    _check_budget(model, system + prompt, max_tokens)
    _stats["misses"] += 1
    _last_call.clear()
    t0 = time.monotonic()
    resp = _call_with_retries(model, system, prompt, temperature, max_tokens)
    latency = round(time.monotonic() - t0, 2)

    truncated = resp.finish_reason == "length"
    usd = cost_usd(model, resp.tokens_in, resp.tokens_out, resp.tokens_cached)
    _append_ledger({
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stage": stage, "model": model, "key": key,
        "tokens_in": resp.tokens_in, "tokens_out": resp.tokens_out, "tokens_cached": resp.tokens_cached,
        "usd": round(usd, 8), "truncated": truncated,
        # observability (2026-12-04): wall time of the call incl. retries, and how many retries it needed
        "latency_s": latency, "retries": _last_call.get("retries", 0),
    })
    if truncated:
        # Keep the partial reply for diagnosis only. It is never served as a cached answer
        # (it lives in a sub-folder the cache lookup does not read).
        dump = cache_dir() / "truncated" / f"{key}.txt"
        dump.parent.mkdir(parents=True, exist_ok=True)
        dump.write_text(resp.text, encoding="utf-8", newline="\n")
        raise Truncated(f"stage={stage} model={model} hit max_tokens={max_tokens}; raise max_tokens or shorten the prompt"
                        f" (partial reply saved to {dump})")

    # The full prompt is stored with the answer: it is the audit trail (e.g. proof of what the test agent saw).
    record = {
        "model": model, "stage": stage, "system": system, "prompt": prompt, "temperature": temperature,
        "max_tokens": max_tokens, "text": resp.text,
        "usage": {"tokens_in": resp.tokens_in, "tokens_out": resp.tokens_out,
                  "tokens_cached": resp.tokens_cached, "usd": round(usd, 8)},
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")
    tmp.replace(path)
    return resp.text
