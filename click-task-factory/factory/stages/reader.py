"""Reader stage (LLM): turn the context pack (real source) into a short facts sheet.

Two-model chain: a READER model reads the real code and lists facts (current signatures, the exact
error text click prints, behaviour that must stay, corrections to the idea); a WRITER model then
writes the spec with those facts. The facts are passed as data, after the stable part of the spec
prompt, so a spec written without facts keeps exactly the same prompt (and cache entry) as before.
"""

from __future__ import annotations

import json

from factory import llm, prompts
from factory.schemas import Feature

PROMPT_VERSION = "v1"
STAGE = "reader"
MAX_TOKENS = 16000


def build_prompt(feature: Feature, context_md: str) -> str:
    return prompts.render(
        prompts.load("reader", PROMPT_VERSION),
        context=context_md,
        feature=json.dumps(feature.model_dump(exclude={"prompt_version"}), indent=2, ensure_ascii=False),
    )


def read_facts(feature: Feature, context_md: str, *, model: str | None = None) -> str:
    """One LLM call. Paid unless cached."""
    return llm.call(build_prompt(feature, context_md), model=model or llm.model_for(STAGE), stage=STAGE,
                    system=prompts.load("system", "v1"), temperature=0.0, max_tokens=MAX_TOKENS).strip()
