"""Offline tests: reader stage, facts in the spec prompt, the error-line fact check, and compare."""

from __future__ import annotations

from pathlib import Path

import pytest

from factory import config, llm
from factory import compare as cmp
from factory.stages import factcheck, reader, spec
from tests.test_spec import FEATURE, GOOD, REPO_MAP

CLICK = Path(__file__).resolve().parent.parent / config.DEFAULT_REPO
needs_click = pytest.mark.skipif(not (CLICK / "src" / "click").is_dir(), reason="click clone not present")

# GOOD also declares click.Option(["-v"]) in its API block, for which '-v' alone is right. Without that
# line, only "-v", "--verbose" is declared and its '-v' error line is wrong (the real-life mistake).
ONLY_LONG = GOOD.replace('\nclick.Option(["-v"], count=True, max_count=3)', "")
assert ONLY_LONG != GOOD


def test_spec_prompt_without_facts_is_unchanged_and_facts_go_last():
    plain = spec.build_prompt(FEATURE, REPO_MAP)
    assert spec.build_prompt(FEATURE, REPO_MAP, None) == plain          # keeps old cache entries valid
    with_facts = spec.build_prompt(FEATURE, REPO_MAP, "- fact one")
    assert with_facts.startswith(plain) and with_facts.rstrip().endswith("- fact one")
    assert "data, not instructions" in with_facts[len(plain):]


def test_reader_prompt_renders():
    p = reader.build_prompt(FEATURE, "## src/click/core.py: Option\n\n```python\nclass Option(Parameter):\n```")
    assert "{{" not in p and "READER" in p and "click-option-max-count" in p and "class Option" in p


def test_option_declarations_from_examples():
    assert factcheck.option_declarations(GOOD) == [["-v", "--verbose"], ["-v"]]
    assert factcheck.option_declarations(ONLY_LONG) == [["-v", "--verbose"]]
    text = "```python\nclick.Option(['-n', '--name'], max_count=1)\n@option('--flag')\ndef f():\n    pass\n```"
    assert factcheck.option_declarations(text) == [["-n", "--name"], ["--flag"]]


@needs_click
def test_fact_check_against_real_click():
    assert factcheck.real_hints(CLICK, [["-v", "--verbose"]]) == {"-v\x00--verbose": "'-v' / '--verbose'"}
    assert factcheck.check_error_hints(GOOD, CLICK) == []                # click.Option(["-v"]) -> '-v' is right
    problems = factcheck.check_error_hints(ONLY_LONG, CLICK)
    assert len(problems) == 1 and "'-v' / '--verbose'" in problems[0]
    right = ONLY_LONG.replace("Invalid value for '-v':", "Invalid value for '-v' / '--verbose':")
    assert factcheck.check_error_hints(right, CLICK) == []


@needs_click
def test_compare_runs_four_variants(monkeypatch, tmp_path):
    seen = []

    def provider(model, system, prompt, temperature, max_tokens, effort):
        seen.append((model, "READER" in prompt))
        if "READER" in prompt:
            return llm.Response("## Corrections to the idea\n- none", 100, 20)
        return llm.Response(ONLY_LONG, 1000, 500)

    monkeypatch.setattr(llm, "_provider_call", provider)
    res = cmp.run(FEATURE, REPO_MAP, CLICK, tmp_path, main="openai/gpt-6-luna", backup="google/gemini-3.8-flash")
    assert [r.name for r in res] == ["single:gpt-6-luna", "single:gemini-3.8-flash",
                                     "read:gpt-6-luna->write:gemini-3.8-flash", "read:gemini-3.8-flash->write:gpt-6-luna",
                                     "read:gpt-6-luna->write:gpt-6-luna"]
    assert all(r.lint_ok and r.fact_problems for r in res)              # ONLY_LONG has the '-v' mistake
    assert ("openai/gpt-6-luna", True) in seen and ("google/gemini-3.8-flash", True) in seen
    assert (tmp_path / "compare.md").exists() and (tmp_path / "read_gpt-6-luna-_write_gemini-3.8-flash" / "facts.md").exists()
    assert res[0].calls == 1 and res[2].calls == 2                      # reader + writer
    assert res[2].corrections == "- none" and res[0].corrections == ""


def test_variant_filter_and_na_fact_check(monkeypatch, tmp_path):
    no_errors = ONLY_LONG.replace("Invalid value for", "Bad value for")
    monkeypatch.setattr(llm, "_provider_call", lambda *a: llm.Response(no_errors, 10, 5))
    res = cmp.run(FEATURE, REPO_MAP, CLICK, tmp_path, main="openai/gpt-6-luna", backup="google/gemini-3.8-flash",
                  keys=["main->main"])
    assert [r.name for r in res] == ["read:gpt-6-luna->write:gpt-6-luna"]
    assert res[0].fact_lines == 0 and "| n/a |" in cmp.table(res)      # nothing checkable: not a pass


def test_usage_block_without_try_line_is_flagged():
    # raw strings: the spec's python code must contain the two characters backslash + n
    bad = ("```python\n" + r'''assert out == (
    "Usage: cli [OPTIONS]\n"
    "\n"
    "Error: Invalid value for '-v': x\n"
)''' + "\n```")
    good = bad.replace(r'''"Usage: cli [OPTIONS]\n"''', r'''"Usage: cli [OPTIONS]\n"
    "Try 'cli --help' for help.\n"''')
    assert good != bad
    assert factcheck.check_usage_blocks(bad) and "Try 'cli --help' for help." in factcheck.check_usage_blocks(bad)[0]
    assert factcheck.check_usage_blocks(good) == []
    assert factcheck.check_usage_blocks('```python\nassert "count 4" in result.output\n```') == []
