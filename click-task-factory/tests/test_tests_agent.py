"""Offline tests for Stage 4b blind test agent (fake model, tiny fake repo; no network)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from factory import llm, run as factory_run
from factory.stages import tests_agent as ta

REPO_MAP = {
    "tag": "8.5.1",
    "public_api": {"Command": "core", "Option": "core", "echo": "utils", "option": "decorators"},
    "param_types": ["IntParamType", "StringParamType"],
    "decorators": ["command(name=None, cls=None, **attrs)", "option(*param_decls, cls=None, **attrs)"],
    "modules": [
        {
            "path": "src/click/core.py",
            "lines": 100,
            "classes": [
                {"name": "Command", "bases": [], "methods": ["__init__(self, name)", "_internal(self)", "invoke(self, ctx)"]},
                {"name": "_SecretHelper", "bases": [], "methods": ["_do(self)"]},
            ],
            "functions": ["hello()", "_private_fn()"],
        }
    ],
    "tests": {"total_test_functions": 999, "files": [{"path": "tests/test_secret.py"}]},
}

SPEC = """# Hello name

## Summary
Add a greeting function hello(name=None).

## API
```python
from click.core import hello
```

## Examples
```python
assert hello("Ann") == "hello Ann"
```
"""

GOOD_TESTS = """```python
import click
import pytest
from click.testing import CliRunner
from click.core import hello


def test_hello_with_name():
    assert hello("Ann") == "hello Ann"


def test_hello_with_bob():
    assert hello("Bob") == "hello Bob"


def test_hello_empty_string():
    assert hello("") == "hello "


def test_hello_cli_runner():
    @click.command()
    @click.argument("name")
    def cmd(name):
        click.echo(hello(name))

    res = CliRunner().invoke(cmd, ["Ada"])
    assert res.exit_code == 0
    assert "hello Ada" in res.output


def test_hello_keyword_argument():
    assert hello(name="Sam") == "hello Sam"


def test_hello_none_default_message():
    assert hello(None) == "hello world"
```
"""


def _fake_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "clickrepo"
    pkg = repo / "src" / "click"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text(
        "from .core import Command, echo, hello\nfrom .decorators import argument, command, option\n",
        encoding="utf-8",
    )
    (pkg / "core.py").write_text(
        'class Command:\n    pass\ndef echo(x):\n    print(x)\ndef hello():\n    return "hi"\n',
        encoding="utf-8",
    )
    (pkg / "decorators.py").write_text(
        "def command(name=None, **kwargs):\n    return lambda f: f\n"
        "def option(*a, **kw):\n    return lambda f: f\n"
        "def argument(*a, **kw):\n    return lambda f: f\n",
        encoding="utf-8",
    )
    (pkg / "testing.py").write_text(
        "from dataclasses import dataclass\n"
        "@dataclass\nclass Result:\n    exit_code: int = 0\n    output: str = ''\n"
        "class CliRunner:\n    def invoke(self, cmd, args=None):\n        return Result(0, 'no')\n",
        encoding="utf-8",
    )
    return repo


@pytest.fixture
def fake(monkeypatch):
    def install(*texts):
        calls = []

        def provider(model, system, prompt, temperature, max_tokens, effort):
            calls.append(prompt)
            return llm.Response(texts[min(len(calls), len(texts)) - 1], 800, 300)

        monkeypatch.setattr(llm, "_provider_call", provider)
        return calls

    return install


def test_public_api_summary_strips_private_and_tests():
    summary = json.loads(ta.public_api_summary(REPO_MAP))
    assert "tests" not in summary
    assert summary["public_api"] == ["Command", "Option", "echo", "option"]
    class_names = [c["name"] for c in summary["public_classes"]]
    assert class_names == ["Command"]
    assert summary["public_classes"][0]["methods"] == ["__init__(self, name)", "invoke(self, ctx)"]
    assert summary["public_functions"] == ["hello()"]


def test_extract_python_unwraps_fence_and_rejects_empty():
    code = ta.extract_python("note\n" + GOOD_TESTS)
    assert code.startswith("import click\n") and code.endswith("\n")
    with pytest.raises(ta.TestsError):
        ta.extract_python("   ")


def test_lint_tests_accepts_good_suite():
    code = ta.extract_python(GOOD_TESTS)
    names, errs = ta.lint_tests(code)
    assert errs == []
    assert len(names) == 6


@pytest.mark.parametrize("bad_code, expected", [
    ("def test_broken(:\n    pass\n", "syntax error"),
    ("import click\ndef test_one():\n    assert 1 == 1\n", "at least 6"),
    (
        "import click\n"
        + "\n".join(f"def test_{i}():\n    assert {i} == {i}" for i in range(5))
        + "\ndef test_0():\n    assert 0 == 0\n",
        "duplicate test function name",
    ),
    (
        "import click\ndef test_0():\n    x = 1\n"
        + "\n".join(f"def test_{i}():\n    assert {i} == {i}" for i in range(1, 6)),
        "no assert",
    ),
    (
        "import click\nimport requests\n"
        + "\n".join(f"def test_{i}():\n    assert {i} == {i}" for i in range(6)),
        "forbidden import",
    ),
    (
        "import click\nfrom click._termui_impl import Pager\n"
        + "\n".join(f"def test_{i}():\n    assert {i} == {i}" for i in range(6)),
        "private module",
    ),
    (
        "import click\nimport time\n"
        + "\n".join(f"def test_{i}():\n    time.sleep(0)\n    assert {i} == {i}" for i in range(6)),
        "forbidden call time.sleep",
    ),
    (
        "import click\n"
        + 'P = r"C:\\secret\\path"\n'
        + "\n".join(f"def test_{i}():\n    assert {i} == {i}" for i in range(6)),
        "hardcoded local path",
    ),
    (
        "\n".join(f"def test_{i}():\n    assert {i} == {i}" for i in range(6)),
        "must import click",
    ),
])
def test_lint_tests_rejects_violations(bad_code, expected):
    _, errs = ta.lint_tests(bad_code)
    assert any(expected in e for e in errs)


def test_nop_check_requires_all_tests_to_fail_on_unpatched_click(tmp_path):
    repo = _fake_repo(tmp_path)
    good = ta.extract_python(GOOD_TESTS)
    res = ta.nop_check(repo, good)
    assert res.ran and res.ok
    assert len(res.collected) == 6
    assert len(res.failed_on_nop) == 6
    assert res.passed_on_nop == []

    # If one test passes on unpatched click, nop_check flags it so nop stays 0.0
    leaking = good.replace('assert hello("Ann") == "hello Ann"', 'assert hello() == "hi"')
    bad = ta.nop_check(repo, leaking)
    assert bad.ran and not bad.ok
    assert any("ALREADY PASS" in p for p in bad.problems())


def test_repair_loop_and_write_files(fake, tmp_path):
    repo = _fake_repo(tmp_path)
    bad_first = GOOD_TESTS.replace('assert hello("Ann") == "hello Ann"', 'assert hello() == "hi"')
    calls = fake(bad_first, GOOD_TESTS)

    res = ta.write_tests("click-hello-name", SPEC, REPO_MAP, repo=repo, check_nop=True)
    assert res.passed and res.attempts == 2 and len(calls) == 2
    assert "ALREADY PASS" in calls[1]
    assert len(res.fail_to_pass) == 6

    cand = tmp_path / "cand"
    path = ta.write_files(res, cand)
    assert path == cand / "tests" / "test_feature.py"
    assert json.loads((cand / "tests" / "fail_to_pass.json").read_text(encoding="utf-8")) == res.fail_to_pass
    rep = json.loads((cand / "tests" / "tests_report.json").read_text(encoding="utf-8"))
    assert rep["passed"] and "solution.patch" in rep["blind_wall"]["excluded"]

    with pytest.raises(FileExistsError):
        ta.write_files(res, cand, force=False)


def test_rejected_tests_saved_without_fail_to_pass(fake, tmp_path):
    fake("import click\ndef test_only_one():\n    assert False\n")
    res = ta.write_tests("click-hello-name", SPEC, REPO_MAP, check_nop=False)
    assert not res.passed and res.attempts == ta.MAX_REPAIRS + 1
    cand = tmp_path / "cand"
    path = ta.write_files(res, cand)
    assert path.name == "test_feature.rejected.py"
    assert not (cand / "tests" / "fail_to_pass.json").exists()


def test_cli_tests_enforces_blind_wall(fake, tmp_path):
    calls = fake(GOOD_TESTS)
    rmap_path = tmp_path / "repo_map.json"
    rmap_path.write_text(json.dumps(REPO_MAP), encoding="utf-8")
    cands = tmp_path / "candidates"
    cand = cands / "click-hello-name"
    (cand / "solution").mkdir(parents=True)
    (cand / "instruction.md").write_text(SPEC, encoding="utf-8")
    # Secret files that the blind test agent MUST NEVER read or see in its prompt
    (cand / "solution" / "solution.patch").write_text("SECRET_PATCH_MARKER_XYZ", encoding="utf-8")
    (cand / "context.md").write_text("SECRET_CONTEXT_MARKER_XYZ", encoding="utf-8")
    (cand / "facts.md").write_text("SECRET_FACTS_MARKER_XYZ", encoding="utf-8")

    r = CliRunner().invoke(
        factory_run.cli,
        ["tests", "--id", "click-hello-name", "--repo-map", str(rmap_path),
         "--candidates-dir", str(cands), "--no-check-nop"],
    )
    assert r.exit_code == 0, r.output
    assert len(calls) == 1
    assert "SECRET_PATCH_MARKER_XYZ" not in calls[0]
    assert "SECRET_CONTEXT_MARKER_XYZ" not in calls[0]
    assert "SECRET_FACTS_MARKER_XYZ" not in calls[0]
    assert (cand / "tests" / "test_feature.py").is_file()
    assert (cand / "tests" / "fail_to_pass.json").is_file()


def test_public_api_summary_accepts_real_repo_map_shapes():
    # the real repo_map.json lists functions as {"signature", "doc"} dicts and methods as strings
    rm = {"modules": [{"classes": [{"name": "Option", "bases": [], "methods": ["__init__(self, x)", "_private(self)"]}],
                       "functions": [{"signature": "pass_context(f)", "doc": "d"}, {"signature": "_hidden()", "doc": ""}]}]}
    s = json.loads(ta.public_api_summary(rm))
    assert s["public_functions"] == ["pass_context(f)"]
    assert s["public_classes"][0]["methods"] == ["__init__(self, x)"]
