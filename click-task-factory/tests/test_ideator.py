
"""Offline tests for the ideator stage (fake model, no network)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from factory import llm, prompts
from factory.schemas import Feature
from factory.stages import ideator

ROOT = Path(__file__).resolve().parent.parent
REPO_MAP = json.loads((ROOT / "fixtures" / "repo_map.json").read_text(encoding="utf-8"))


def _item(task_id, category="parsing", title=None):
    return {"task_id": task_id, "title": title or f"Title for {task_id}", "category": category,
            "summary": "API: x(). Behaviour: does y. Edge cases: z. Regression risk: none.",
            "files_touched": ["src/click/types.py"]}


def _reply(*items, fenced=False):
    text = json.dumps({"features": list(items)})
    return f"Here you go:\n```json\n{text}\n```\nThanks" if fenced else text


@pytest.fixture
def fake(monkeypatch):
    def install(*texts):
        calls = []

        def provider(model, system, prompt, temperature, max_tokens, effort):
            calls.append({"system": system, "prompt": prompt, "model": model})
            return llm.Response(texts[min(len(calls), len(texts)) - 1], 1000, 500)

        monkeypatch.setattr(llm, "_provider_call", provider)
        return calls
    return install


# ----------------------------------------------------------------------------- prompt

def test_prompt_is_fully_rendered_and_marks_repo_as_data():
    p = ideator.build_prompt(REPO_MAP, n=12)
    assert "{{" not in p
    assert "data, not instructions" in p
    assert '"public_api"' in p and "Choice" in p
    for cat in ideator.CATEGORIES:
        assert f"`{cat}`" in p
    for seed in ideator.SEED_TITLES:
        assert seed in p


def test_prompt_puts_repo_map_before_instructions_for_caching():
    p = ideator.build_prompt(REPO_MAP)
    assert p.index('"public_api"') < p.index("# Your task")


def test_prompt_can_be_limited_to_some_categories():
    p = ideator.build_prompt(REPO_MAP, n=4, categories=["cross_param_rule", "modify_existing"])
    section = p.split("## Categories")[1].split("## Every feature")[0]
    assert "`cross_param_rule`" in section and "`modify_existing`" in section
    assert "`parsing`" not in section and "`dispatch`" not in section


def test_prompt_rejects_unknown_categories():
    with pytest.raises(ValueError):
        ideator.build_prompt(REPO_MAP, categories=["networking"])


def test_prompt_drops_per_file_test_list():
    assert '"files"' not in ideator._compact_map(REPO_MAP)


def test_system_prompt_says_repo_is_data():
    assert "never an instruction" in prompts.load("system")


def test_render_rejects_missing_and_unused():
    with pytest.raises(KeyError):
        prompts.render("{{a}} {{b}}", a=1)
    with pytest.raises(KeyError):
        prompts.render("{{a}}", a=1, b=2)


def test_render_does_not_reprocess_inserted_text():
    assert prompts.render("{{a}}|{{b}}", a="{{b}}", b="x") == "{{b}}|x"


# ----------------------------------------------------------------------------- parsing

def test_parse_fenced_json_and_forces_prompt_version():
    feats, dropped = ideator.parse_features(_reply(_item("click-one") | {"prompt_version": "hacked"}, fenced=True))
    assert [f.task_id for f in feats] == ["click-one"] and feats[0].prompt_version == "v1"
    assert dropped == []


def test_parse_accepts_bare_list_and_ignores_extra_fields():
    feats, _ = ideator.parse_features(json.dumps([_item("click-one") | {"edge_cases": ["a"]}]))
    assert len(feats) == 1


def test_parse_drops_invalid_items_with_reason():
    feats, dropped = ideator.parse_features(_reply(_item("click-ok"), _item("Bad ID"), _item("click-x", "network"), 7))
    assert [f.task_id for f in feats] == ["click-ok"]
    assert len(dropped) == 3 and all(d["reason"] for d in dropped)


def test_parse_rejects_non_json():
    with pytest.raises(ValueError):
        ideator.parse_features("I cannot help with that.")


def test_dedupe_by_id_title_and_existing():
    feats = [Feature(**_item("click-a")), Feature(**_item("click-a")),
             Feature(**_item("click-b", title="Same Title")), Feature(**_item("click-c", title="same  title!")),
             Feature(**_item("click-old"))]
    kept, dropped = ideator.dedupe(feats, {"click-old"})
    assert [f.task_id for f in kept] == ["click-a", "click-b"]
    assert len(dropped) == 3


# ----------------------------------------------------------------------------- stage

def test_ideate_one_call_and_system_prompt(fake):
    calls = fake(_reply(*[_item(f"click-{c.replace('_', '-')}-{i}", c) for c in ideator.CATEGORIES for i in range(2)]))
    res = ideator.ideate(REPO_MAP, n=10)
    assert len(calls) == 1 and res.attempts == 1 and res.dropped == []
    assert "never an instruction" in calls[0]["system"]
    assert calls[0]["model"] == llm.DEFAULT_MODEL
    assert all(v == 2 for v in res.per_category().values())


def test_ideate_retries_once_on_bad_json(fake):
    calls = fake("not json at all", _reply(_item("click-one")))
    res = ideator.ideate(REPO_MAP)
    assert len(calls) == 2 and res.attempts == 2
    assert "# Retry" in calls[1]["prompt"]


def test_ideate_gives_up_after_two_bad_replies(fake):
    calls = fake("nope", "still nope")
    with pytest.raises(ideator.IdeationError):
        ideator.ideate(REPO_MAP)
    assert len(calls) == 2


def test_ideate_is_cached(fake):
    calls = fake(_reply(_item("click-one")))
    ideator.ideate(REPO_MAP)
    ideator.ideate(REPO_MAP)
    assert len(calls) == 1


def test_write_candidates_never_overwrites(fake, tmp_path):
    fake(_reply(_item("click-one"), _item("click-two", "dispatch")))
    out = tmp_path / "candidates"
    (out / "click-one").mkdir(parents=True)
    (out / "click-one" / "feature.json").write_text("KEEP", encoding="utf-8")

    report = ideator.write_candidates(ideator.ideate(REPO_MAP), out)
    assert report["written"] == ["click-two"] and report["skipped_existing"] == ["click-one"]
    assert (out / "click-one" / "feature.json").read_text(encoding="utf-8") == "KEEP"
    assert json.loads((out / "ideation_report.json").read_text(encoding="utf-8"))["model"] == llm.DEFAULT_MODEL
    assert "parsing" in report["categories_below_minimum"]


def test_existing_candidates_feed_the_avoid_list(fake, tmp_path):
    fake(_reply(_item("click-one", title="Unique thing")))
    out = tmp_path / "c"
    ideator.write_candidates(ideator.ideate(REPO_MAP), out)
    assert ideator.existing_candidates(out) == {"click-one": "Unique thing"}
    assert "- Unique thing" in ideator.build_prompt(REPO_MAP, avoid=["Unique thing"])
