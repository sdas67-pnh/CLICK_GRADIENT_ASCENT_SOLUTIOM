"""Cheap live checks of the LLM setup. Each paid call costs a fraction of a cent.

    python -m factory.smoke            # one tiny call to the default model, twice (2nd must come from cache)
    python -m factory.smoke --models   # list the models this key can call (no token cost)
    python -m factory.smoke --claude   # try a Claude model; expect TierLocked on Tier 0

Never prints the API key.
"""

from __future__ import annotations

import json
import os

import click

from factory import llm

# Model ID format for Claude on the Orchestrator API is unverified; override with SMOKE_CLAUDE_MODEL.
CLAUDE_PROBE_MODEL = os.environ.get("SMOKE_CLAUDE_MODEL", "anthropic/claude-haiku-5-5")


def _load_env() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv()


def _list_models() -> None:
    try:
        from openai import OpenAI
    except ImportError as e:
        raise click.ClickException("the 'openai' package is not installed") from e
    key = os.environ.get("PERPLEXITY_API_KEY", "").strip()
    if not key:
        raise click.ClickException("PERPLEXITY_API_KEY is not set")
    client = OpenAI(api_key=key, base_url=llm.PERPLEXITY_BASE_URL, max_retries=0)
    for m in client.models.list():
        click.echo(json.dumps(m.model_dump(), default=str))


@click.command()
@click.option("--models", "list_models", is_flag=True, help="List callable models (no token cost).")
@click.option("--claude", is_flag=True, help="Probe a Claude model (expect TierLocked on Tier 0).")
def main(list_models: bool, claude: bool) -> None:
    _load_env()
    if list_models:
        _list_models()
        return

    model = CLAUDE_PROBE_MODEL if claude else llm.model_for("default")
    before = llm.spent_usd()
    try:
        first = llm.call("Reply with exactly the word OK.", model=model, stage="smoke", max_tokens=1000)
        mid = llm.spent_usd()
        second = llm.call("Reply with exactly the word OK.", model=model, stage="smoke", max_tokens=1000)
    except llm.TierLocked as e:
        click.echo(f"LOCKED: {e}")
        return
    after = llm.spent_usd()

    click.echo(f"model:        {model}")
    click.echo(f"reply:        {first.strip()!r}")
    click.echo(f"first call:   ${mid - before:.6f}")
    click.echo(f"second call:  ${after - mid:.6f} ({'from cache' if after == mid and first == second else 'NOT cached?'})")
    click.echo(f"total spent:  ${after:.6f}")


if __name__ == "__main__":
    main()
