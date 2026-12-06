"""Offline tests for the solution agent (fake model, temp copy of a tiny fake repo; no network)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from factory import llm
from factory.schemas import Feature
from factory.stages import solution as sol

FEATURE = Feature(task_id="click-hello-name", title="Hello name", category="other",
                  summary="Add a name parameter to hello().", files_touched=["src/click/core.py"])

SPEC = """# Hello name

## Summary
x

## Examples

```python
from click.core import hello
assert hello("Ann") == "hello Ann"
```

## Constraints
x
"""

GOOD_REPLY = """FILE: src/click/core.py
<<<<<<< SEARCH
def hello():
    return "hello"
=======
def hello(name=None):
    return "hello" if name is None else f"hello {name}"
>>>>>>> REPLACE
"""


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "clickrepo"
    pkg = repo / "src" / "click"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "core.py").write_text('def hello():\n    return "hello"\n\n\ndef other():\n    return 1\n', encoding="utf-8")
    (repo / "tests").mkdir()
    return repo


@pytest.fixture
def fake(monkeypatch):
    def install(*texts):
        calls = []

        def provider(model, system, prompt, temperature, max_tokens, effort):
            calls.append(prompt)
            return llm.Response(texts[min(len(calls), len(texts)) - 1], 1000, 200)

        monkeypatch.setattr(llm, "_provider_call", provider)
        return calls
    return install


def test_parse_and_apply_edits(tmp_path):
    files = sol.files_for(FEATURE, _repo(tmp_path))
    assert set(files) == {"src/click/core.py", "src/click/__init__.py"}
    edits = sol.parse_edits("Sure!\n```\n" + GOOD_REPLY + "```")
    assert len(edits) == 1 and edits[0].path == "src/click/core.py"
    after = sol.apply_edits(files, edits)
    assert 'f"hello {name}"' in after["src/click/core.py"] and "def other" in after["src/click/core.py"]
    patch = sol.make_patch(files, after)
    assert patch.startswith("--- a/src/click/core.py\n+++ b/src/click/core.py") and "+def hello(name=None):" in patch


@pytest.mark.parametrize("reply, msg", [
    ("no blocks here", "no edit blocks"),
    (GOOD_REPLY.replace("def hello():", "def helo():", 1), "not found"),
    (GOOD_REPLY.replace("src/click/core.py", "tests/test_x.py"), "not allowed"),
    (GOOD_REPLY.replace("src/click/core.py", "src/click/../../evil.py"), "not allowed"),
    (GOOD_REPLY.replace("src/click/core.py", "src/click/types.py"), "not one of the files"),
])
def test_bad_edits_are_rejected(tmp_path, reply, msg):
    files = sol.files_for(FEATURE, _repo(tmp_path))
    with pytest.raises(sol.EditError, match=msg):
        sol.apply_edits(files, sol.parse_edits(reply))


def test_ambiguous_search_is_rejected():
    files = {"src/click/core.py": "x = 1\nx = 1\n"}
    edits = [sol.Edit("src/click/core.py", "x = 1", "x = 2")]
    with pytest.raises(sol.EditError, match="found 2 times"):
        sol.apply_edits(files, edits)


def test_example_blocks_only_from_examples_section():
    text = "## API\n\n```python\nignored()\n```\n\n## Examples\n\n```python\na = 1\n```\n\n## Constraints\n\n```python\nno()\n```\n"
    assert sol.example_blocks(text) == ["a = 1\n"]


def test_good_solution_passes_examples_and_is_written(fake, tmp_path):
    calls = fake(GOOD_REPLY)
    res = sol.write_solution(FEATURE, SPEC, _repo(tmp_path), run_suite=False)
    assert res.passed and res.attempts == 1 and len(calls) == 1
    assert res.check.examples_total == 1 and not res.check.examples_failed
    assert "def hello():" in calls[0] and "# The specification" in calls[0]
    path = sol.write_files(res, tmp_path / "cand")
    assert path.name == "solution.patch"
    assert json.loads((tmp_path / "cand" / "solution" / "solution_report.json").read_text(encoding="utf-8"))["passed"]
    # the original clone is never changed
    assert (tmp_path / "clickrepo" / "src" / "click" / "core.py").read_text(encoding="utf-8").startswith("def hello():")


def test_failing_example_triggers_repair_with_the_error(fake, tmp_path):
    wrong = GOOD_REPLY.replace('f"hello {name}"', 'f"hi {name}"')
    calls = fake(wrong, GOOD_REPLY)
    res = sol.write_solution(FEATURE, SPEC, _repo(tmp_path), run_suite=False)
    assert res.passed and res.attempts == 2
    assert "spec example failed" in calls[1] and "AssertionError" in calls[1]


def test_unapplicable_edits_are_repaired_then_rejected(fake, tmp_path):
    fake("no blocks")
    res = sol.write_solution(FEATURE, SPEC, _repo(tmp_path), run_suite=False)
    assert not res.passed and res.attempts == 1 + sol.MAX_REPAIRS
    assert sol.write_files(res, tmp_path / "cand").name == "solution.rejected.patch"
