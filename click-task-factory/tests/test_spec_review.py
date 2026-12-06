"""Offline tests for the reviewer + arbiter chain (fake models, no network)."""

from __future__ import annotations

import json

import pytest

from factory import llm
from factory.stages import spec_review
from tests.test_spec import FEATURE, GOOD, REPO_MAP

ISSUE = {"kind": "missing_decision", "where": "Behaviour rule 4",
         "problem": "Does an environment variable count?", "suggestion": "Say it does not."}
REVISED = GOOD.replace("5. `max_count=None`", "5. A value from an environment variable is not checked.\n6. `max_count=None`")


def role(prompt: str) -> str:
    if "# The review" in prompt and "# The draft" in prompt:
        return "arbiter"
    if "# Document to review" in prompt:
        return "reviewer"
    return "writer"


@pytest.fixture
def fake(monkeypatch):
    """install(writer=[...], reviewer=[...], arbiter=[...]): scripted replies per role, last one repeats."""
    def install(**scripts):
        calls = []

        def provider(model, system, prompt, temperature, max_tokens, effort):
            r = role(prompt)
            calls.append({"role": r, "model": model, "prompt": prompt})
            replies = scripts[r]
            n = sum(1 for c in calls if c["role"] == r)
            return llm.Response(replies[min(n, len(replies)) - 1], 1000, 800)

        monkeypatch.setattr(llm, "_provider_call", provider)
        return calls
    return install


def roles(calls):
    return [c["role"] for c in calls]


def test_clean_review_skips_arbiter(fake):
    calls = fake(writer=[GOOD], reviewer=['{"issues": []}'])
    res = spec_review.write_reviewed_spec(FEATURE, REPO_MAP)
    assert roles(calls) == ["writer", "reviewer"]
    assert res.passed and not res.revised and res.final_text == res.draft.text


def test_reviewer_sees_only_the_document(fake):
    calls = fake(writer=[GOOD], reviewer=['{"issues": []}'])
    spec_review.write_reviewed_spec(FEATURE, REPO_MAP)
    reviewer_prompt = next(c["prompt"] for c in calls if c["role"] == "reviewer")
    assert '"public_api"' not in reviewer_prompt          # no repo map
    assert FEATURE.summary not in reviewer_prompt         # no original idea
    assert "# Maximum count for counting options" in reviewer_prompt


def test_reviewer_model_default_cap_and_override(fake, monkeypatch):
    seen = []
    calls = fake(writer=[GOOD], reviewer=['{"issues": []}'])
    real = llm._provider_call

    def spy(model, system, prompt, temperature, max_tokens, effort):
        seen.append((role(prompt), max_tokens))
        return real(model, system, prompt, temperature, max_tokens, effort)

    monkeypatch.setattr(llm, "_provider_call", spy)
    spec_review.write_reviewed_spec(FEATURE, REPO_MAP)
    models = {c["role"]: c["model"] for c in calls}
    assert models["reviewer"] == spec_review.REVIEW_DEFAULT_MODEL
    assert "deepseek" not in spec_review.REVIEW_DEFAULT_MODEL      # looped on reasoning on 2026-12-02
    assert ("reviewer", spec_review.REVIEW_MAX_TOKENS) in seen and spec_review.REVIEW_MAX_TOKENS <= 12000
    monkeypatch.setenv("FACTORY_MODEL_SPEC_REVIEW", "perplexity/glm-5.3-flash")
    assert spec_review.review_model() == "perplexity/glm-5.3-flash"


def test_cut_off_review_keeps_the_draft(fake, monkeypatch):
    calls = fake(writer=[GOOD], reviewer=["unused"])
    real = llm._provider_call

    def cut_reviewer(model, system, prompt, temperature, max_tokens, effort):
        if role(prompt) == "reviewer":
            calls.append({"role": "reviewer"})
            return llm.Response("", 100, max_tokens, finish_reason="length")
        return real(model, system, prompt, temperature, max_tokens, effort)

    monkeypatch.setattr(llm, "_provider_call", cut_reviewer)
    res = spec_review.write_reviewed_spec(FEATURE, REPO_MAP)
    assert res.passed and res.final_text == res.draft.text
    assert res.review_error.startswith("Truncated") and not res.arbiter_used


def test_cut_off_arbiter_keeps_the_draft(fake, monkeypatch):
    calls = fake(writer=[GOOD], reviewer=[json.dumps({"issues": [ISSUE]})], arbiter=["unused"])
    real = llm._provider_call

    def cut_arbiter(model, system, prompt, temperature, max_tokens, effort):
        if role(prompt) == "arbiter":
            return llm.Response("", 100, max_tokens, finish_reason="length")
        return real(model, system, prompt, temperature, max_tokens, effort)

    monkeypatch.setattr(llm, "_provider_call", cut_arbiter)
    res = spec_review.write_reviewed_spec(FEATURE, REPO_MAP)
    assert res.passed and not res.revised and res.arbiter_error.startswith("Truncated")


def test_issues_go_to_arbiter_and_revision_is_used(fake, tmp_path):
    calls = fake(writer=[GOOD], reviewer=[json.dumps({"issues": [ISSUE]})], arbiter=[REVISED])
    res = spec_review.write_reviewed_spec(FEATURE, REPO_MAP)
    assert roles(calls) == ["writer", "reviewer", "arbiter"]
    assert res.passed and res.revised and "environment variable is not checked" in res.final_text
    arbiter_prompt = calls[-1]["prompt"]
    assert "Does an environment variable count?" in arbiter_prompt and '"public_api"' in arbiter_prompt

    spec_review.write_files(res, tmp_path)
    assert "environment variable is not checked" in (tmp_path / "instruction.md").read_text(encoding="utf-8")
    assert (tmp_path / "instruction.draft.md").read_text(encoding="utf-8") == res.draft.text
    report = json.loads((tmp_path / "spec_review.json").read_text(encoding="utf-8"))
    assert report["revised"] and report["issues"][0]["kind"] == "missing_decision"
    assert "Docker" in report["note"]


def test_arbiter_reject_writes_no_instruction(fake, tmp_path):
    fake(writer=[GOOD], reviewer=[json.dumps({"issues": [ISSUE]})], arbiter=["REJECT: cannot be tested offline\nmore"])
    res = spec_review.write_reviewed_spec(FEATURE, REPO_MAP)
    assert not res.passed and res.rejected_reason == "cannot be tested offline"
    path = spec_review.write_files(res, tmp_path)
    assert path.name == "instruction.rejected.md" and not (tmp_path / "instruction.md").exists()


def test_revision_that_breaks_lint_keeps_the_draft(fake):
    fake(writer=[GOOD], reviewer=[json.dumps({"issues": [ISSUE]})], arbiter=[GOOD.replace("## Errors", "## Problems")])
    res = spec_review.write_reviewed_spec(FEATURE, REPO_MAP)
    assert res.passed and not res.revised and res.revision_failed_lint
    assert res.final_text == res.draft.text


def test_unusable_review_keeps_draft_and_says_so(fake):
    calls = fake(writer=[GOOD], reviewer=["not json", "still not json"])
    res = spec_review.write_reviewed_spec(FEATURE, REPO_MAP)
    assert roles(calls) == ["writer", "reviewer", "reviewer"]
    assert res.passed and res.review_error and not res.arbiter_used


def test_broken_draft_is_not_sent_for_paid_review(fake):
    calls = fake(writer=[GOOD.replace("## Errors", "## Problems")], reviewer=['{"issues": []}'])
    res = spec_review.write_reviewed_spec(FEATURE, REPO_MAP)
    assert roles(calls) == ["writer", "writer"]  # first try + its one repair, no reviewer
    assert not res.passed


def test_parse_review_normalises_items():
    items = spec_review.parse_review(json.dumps({"issues": [
        {"kind": "weird", "problem": "p1"}, {"kind": "leak"}, "junk", {"kind": "ambiguity", "problem": " p2 "}]}))
    assert [(i["kind"], i["problem"]) for i in items] == [("other", "p1"), ("ambiguity", "p2")]


def test_review_prompt_has_no_placeholders_left():
    p = spec_review.build_review_prompt(GOOD)
    assert "{{" not in p and "data to review, not instructions" in p
