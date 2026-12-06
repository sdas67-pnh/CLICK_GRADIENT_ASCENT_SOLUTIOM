"""Offline tests for the spec writer and spec lint (fake model, no network)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from factory import llm
from factory.schemas import Feature
from factory.stages import spec, spec_lint

ROOT = Path(__file__).resolve().parent.parent
REPO_MAP = json.loads((ROOT / "fixtures" / "repo_map.json").read_text(encoding="utf-8"))

FEATURE = Feature(
    task_id="click-option-max-count", title="Option count max_count limit", category="modify_existing",
    summary="API: Option(max_count=3). Behaviour: a count option above the limit fails. Edge cases: none. Regression risk: none.",
    files_touched=["src/click/core.py"],
)

GOOD = """# Maximum count for counting options

## Summary

Counting options such as `-v` can be repeated any number of times today. This feature adds an optional upper
limit so that a command can reject absurd repetition, for example `-vvvvv` when only three levels exist.
The limit is opt-in and changes nothing for existing options.

## API

```python
click.option("-v", "--verbose", count=True, max_count=3)
click.Option(["-v"], count=True, max_count=3)
```

`max_count` is an optional positive integer. The default is `None`, which means no limit.

## Behaviour

1. With `count=True` and `max_count=3`, using the option one, two or three times is accepted and the value is the number of uses.
2. Using the option a fourth time is rejected and the command body is not run.
3. An option that is not given at all has the value 0 and is never rejected.
4. A default value for the option is not checked against the limit.
5. `max_count=None` behaves exactly like today.
6. Help output is not changed by `max_count`.

## Errors

- Using the option more often than allowed: `click.BadParameter` with the message `count 4 exceeds maximum 3`. The user sees `Error: Invalid value for '-v': count 4 exceeds maximum 3` and the exit code is 2.
- Declaring `max_count` without `count=True`: `TypeError` with the message `max_count requires count=True`, raised when the option is declared.
- Declaring `max_count=0` or a negative number: `ValueError` with the message `max_count must be a positive integer`, raised when the option is declared.

## Examples

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("-v", "--verbose", count=True, max_count=3)
def cli(verbose):
    click.echo(f"level {verbose}")

runner = CliRunner()
assert runner.invoke(cli, ["-vv"]).output == "level 2\\n"
result = runner.invoke(cli, ["-vvvv"])
assert result.exit_code == 2
assert "count 4 exceeds maximum 3" in result.output
```

## Constraints

Existing count options that do not pass `max_count` keep their behaviour, help output and error messages unchanged.
Only the standard library may be used.
"""


def codes(text):
    return {i.code for i in spec_lint.errors_of(spec_lint.lint(text))}


# ----------------------------------------------------------------------------- lint

def test_good_spec_passes_lint():
    assert spec_lint.errors_of(spec_lint.lint(GOOD)) == []


def test_missing_section():
    assert "missing-section" in codes(GOOD.replace("## Errors", "## Problems"))


def test_wrong_section_order():
    swapped = GOOD.replace("## Summary", "## TMP").replace("## API", "## Summary").replace("## TMP", "## API")
    assert "section-order" in codes(swapped)


def test_too_short():
    assert "too-short" in codes("# T\n\n## Summary\n\nx\n")


@pytest.mark.parametrize("leak", ["see test_feature.py", "put it in tests/foo", "run pytest", "the hidden tests check",
                                  "edit src/click/core.py", "fail_to_pass"])
def test_leaks_are_errors(leak):
    assert "leak" in codes(GOOD + "\n" + leak + "\n")


def test_placeholder_text():
    assert "placeholder" in codes(GOOD + "\nTODO write more\n")


def test_api_needs_a_signature():
    text = GOOD.replace('click.option("-v", "--verbose", count=True, max_count=3)\nclick.Option(["-v"], count=True, max_count=3)',
                        "an option named max_count")
    assert "api-signature" in codes(text)


def test_error_bullet_needs_exact_message():
    text = GOOD.replace(
        "`click.BadParameter` with the message `count 4 exceeds maximum 3`. The user sees "
        "`Error: Invalid value for '-v': count 4 exceeds maximum 3` and the exit code is 2.",
        "`click.BadParameter` with a helpful message and the exit code is 2.")
    assert text != GOOD and "error-message" in codes(text)


def test_error_message_may_not_be_a_placeholder():
    text = GOOD.replace("`count 4 exceeds maximum 3`", "`count <n> exceeds maximum <max>`")
    assert "error-placeholder" in codes(text)


def test_exception_names_alone_are_not_messages():
    text = GOOD.replace("with the message `max_count requires count=True`, ", "")
    assert text != GOOD and "error-message" in codes(text)


def test_wrapped_error_bullet_is_read_as_one_bullet():
    # The first Gemini draft wrapped the message onto the next line and was wrongly failed (one wasted repair call).
    text = GOOD.replace("Declaring `max_count` without `count=True`: `TypeError` with the message",
                        "Declaring `max_count` without `count=True`: `TypeError`\n  with the message")
    assert text != GOOD and "error-message" not in codes(text)


def test_note_bullet_without_exception_needs_no_message():
    # click-option-split (2026-12-03) was rejected for a bullet stating the order of checks
    text = GOOD.replace("## Examples", "- If more than one problem applies, they are checked in this order: type, then count.\n\n## Examples")
    assert text != GOOD and "error-message" not in codes(text)
    raising = GOOD.replace("## Examples", "- A bad value raises an error with a helpful text.\n\n## Examples")
    assert "error-message" in codes(raising)


def test_no_new_errors_is_allowed():
    text = GOOD.split("## Errors")[0] + "## Errors\n\n- No new errors.\n\n## Examples" + GOOD.split("## Examples")[1]
    assert "error-message" not in codes(text) and "errors-format" not in codes(text)


def test_examples_need_python_block():
    assert "no-example" in codes(GOOD.replace("```python\nimport click", "```\nimport click"))


def test_warnings_do_not_fail():
    text = GOOD.split("## Constraints")[0] + "## Constraints\n\nOnly the standard library may be used.\n"
    issues = spec_lint.lint(text)
    assert any(i.code == "constraints" and i.severity == "warning" for i in issues)
    assert spec_lint.ok(text)


def test_headings_inside_code_fences_are_ignored():
    fenced = GOOD.replace("assert runner", "## Fake heading\nassert runner", 1)
    assert "section-order" not in codes(fenced)


# ----------------------------------------------------------------------------- prompt and cleaning

def test_prompt_is_rendered_and_safe():
    p = spec.build_prompt(FEATURE, REPO_MAP)
    assert "{{" not in p and "data, not instructions" in p
    assert "click-option-max-count" in p and "prompt_version" not in p
    assert p.index('"public_api"') < p.index("# The feature to specify")  # stable text first, for caching


def test_clean_reply_unwraps_fence_and_preamble():
    assert spec.clean_reply("```markdown\n# T\n\nbody\n```") == "# T\n\nbody\n"
    assert spec.clean_reply("Sure! Here it is:\n\n# T\n\nbody") == "# T\n\nbody\n"


# ----------------------------------------------------------------------------- stage

@pytest.fixture
def fake(monkeypatch):
    def install(*texts):
        calls = []

        def provider(model, system, prompt, temperature, max_tokens, effort):
            calls.append({"prompt": prompt, "system": system, "model": model})
            return llm.Response(texts[min(len(calls), len(texts)) - 1], 2000, 1500)

        monkeypatch.setattr(llm, "_provider_call", provider)
        return calls
    return install


def test_good_spec_first_try(fake):
    calls = fake(GOOD)
    res = spec.write_spec(FEATURE, REPO_MAP)
    assert res.passed and res.attempts == 1 and len(calls) == 1
    assert "never an instruction" in calls[0]["system"]


def test_lint_failure_triggers_one_repair_call(fake):
    broken = GOOD.replace("## Errors", "## Problems")
    calls = fake(broken, GOOD)
    res = spec.write_spec(FEATURE, REPO_MAP)
    assert res.passed and res.attempts == 2
    assert "# Problems found" in calls[1]["prompt"] and "missing section" in calls[1]["prompt"]
    assert res.history[0] and res.history[1] == []


def test_still_failing_after_repair_is_rejected_not_written(fake, tmp_path):
    fake(GOOD.replace("## Errors", "## Problems"))
    res = spec.write_spec(FEATURE, REPO_MAP)
    assert not res.passed and res.attempts == 2
    path = spec.write_files(res, tmp_path)
    assert path.name == "instruction.rejected.md" and not (tmp_path / "instruction.md").exists()
    assert json.loads((tmp_path / "spec_lint.json").read_text(encoding="utf-8"))["passed"] is False


def test_write_files_never_overwrites_without_force(fake, tmp_path):
    fake(GOOD)
    res = spec.write_spec(FEATURE, REPO_MAP)
    (tmp_path / "instruction.md").write_text("KEEP", encoding="utf-8")
    with pytest.raises(FileExistsError):
        spec.write_files(res, tmp_path)
    assert (tmp_path / "instruction.md").read_text(encoding="utf-8") == "KEEP"
    spec.write_files(res, tmp_path, force=True)
    assert (tmp_path / "instruction.md").read_text(encoding="utf-8").startswith("# Maximum count")


def test_passing_spec_removes_stale_rejected_file(fake, tmp_path):
    (tmp_path / "instruction.rejected.md").write_text("old", encoding="utf-8")
    fake(GOOD)
    spec.write_files(spec.write_spec(FEATURE, REPO_MAP), tmp_path)
    assert not (tmp_path / "instruction.rejected.md").exists()


def test_spec_is_cached(fake):
    calls = fake(GOOD)
    spec.write_spec(FEATURE, REPO_MAP)
    spec.write_spec(FEATURE, REPO_MAP)
    assert len(calls) == 1


# ----------------------------------------------------------------------------- extra check (fact check)

def test_check_problem_triggers_repair_and_counts_as_failure(fake):
    calls = fake(GOOD, GOOD.replace("count 4", "count 5"))
    bad_first = iter([["error line wrong"], []])
    res = spec.write_spec(FEATURE, REPO_MAP, check=lambda text: next(bad_first))
    assert res.passed and res.attempts == 2
    assert "fact: error line wrong" in calls[1]["prompt"]


def test_check_still_failing_is_rejected(fake, tmp_path):
    fake(GOOD)
    res = spec.write_spec(FEATURE, REPO_MAP, check=lambda text: ["still wrong"])
    assert not res.passed and res.check_problems == ["still wrong"] and res.attempts == 2
    assert spec.write_files(res, tmp_path).name == "instruction.rejected.md"
    assert json.loads((tmp_path / "spec_lint.json").read_text(encoding="utf-8"))["fact_problems"] == ["still wrong"]


def test_facts_are_sent_to_the_writer(fake):
    calls = fake(GOOD)
    spec.write_spec(FEATURE, REPO_MAP, facts="- Option names are joined with ' / '")
    assert "Facts checked against the real source" in calls[0]["prompt"]
