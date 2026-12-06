

"""Tests for the repo analyzer: a tiny fake package, plus the real click clone when present."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from factory import config
from factory.stages import analyzer

ROOT = Path(__file__).resolve().parent.parent
CLICK = ROOT / config.DEFAULT_REPO


def _fake_repo(tmp_path: Path) -> Path:
    pkg = tmp_path / "src" / "click"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text(
        "from .types import Choice as Choice\nfrom .types import ParamType as ParamType\n", encoding="utf-8")
    (pkg / "types.py").write_text(
        '"""Types module."""\n'
        "import typing as t\n"
        "class ParamType:\n"
        '    """Base."""\n'
        "    def convert(self, value: t.Any, param=None, ctx=None) -> t.Any: ...\n"
        "    def _private(self): ...\n"
        "class Choice(ParamType):\n"
        '    """Pick one."""\n'
        "    def __init__(self, choices, case_sensitive: bool = True) -> None: ...\n"
        "class Special(Choice): ...\n"
        "class _Hidden(ParamType): ...\n"
        "class Generic2(ParamType[int]): ...\n"          # generic base, like click's real types
        "class ViaPrivate(_Hidden): ...\n"                # chain through a private base
        "class Unrelated(t.Generic[int]): ...\n"
        "def helper(a, /, b, *args, c=1, **kw):\n"
        '    """Help.\n\n    More."""\n', encoding="utf-8")
    (pkg / "_compat.py").write_text("def x(): ...\n", encoding="utf-8")
    (pkg / "decorators.py").write_text("def option(*param_decls, cls=None, **attrs): ...\n", encoding="utf-8")
    tests = tmp_path / "tests" / "sub"
    tests.mkdir(parents=True)
    (tmp_path / "tests" / "test_a.py").write_text(
        "def test_one(): ...\ndef helper(): ...\nclass TestX:\n    def test_two(self): ...\n    def other(self): ...\n",
        encoding="utf-8")
    (tests / "test_b.py").write_text("async def test_three(): ...\n", encoding="utf-8")
    return tmp_path


def test_signature_drops_annotations_and_keeps_shape():
    fn = ast.parse("def f(a, /, b: int = 1, *args, c=None, **kw) -> str: ...").body[0]
    assert analyzer.signature(fn) == "f(a, /, b=1, *args, c=None, **kw)"


def test_signature_bare_star():
    fn = ast.parse("def f(a, *, b): ...").body[0]
    assert analyzer.signature(fn) == "f(a, *, b)"


def test_fake_repo_map(tmp_path):
    m = analyzer.analyze(_fake_repo(tmp_path))
    assert m["public_api"] == {"Choice": "types", "ParamType": "types"}
    assert m["param_types"] == ["Choice", "Generic2", "Special", "ViaPrivate"]  # transitive; private not listed
    assert m["decorators"] == ["option(*param_decls, cls=None, **attrs)"]
    paths = [mod["path"] for mod in m["modules"]]
    assert "src/click/_compat.py" not in paths                # private modules skipped
    types = next(mod for mod in m["modules"] if mod["path"] == "src/click/types.py")
    base = next(c for c in types["classes"] if c["name"] == "ParamType")
    assert base["methods"] == ["convert(self, value, param=None, ctx=None)"]   # _private dropped
    assert types["functions"][0] == {"signature": "helper(a, /, b, *args, c=1, **kw)", "doc": "Help."}
    assert m["tests"]["total_test_functions"] == 3
    assert m["base_commit"] is None and m["matches_pinned_commit"] is False  # not a git repo


def test_missing_package_is_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        analyzer.analyze(tmp_path)


def test_write_is_deterministic(tmp_path):
    repo = _fake_repo(tmp_path / "r")
    a = analyzer.write_repo_map(repo, tmp_path / "a.json")
    analyzer.write_repo_map(repo, tmp_path / "b.json")
    assert (tmp_path / "a.json").read_bytes() == (tmp_path / "b.json").read_bytes()
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8")) == a


@pytest.mark.skipif(not (CLICK / "src" / "click").is_dir(), reason="click clone not present")
def test_real_click_map():
    m = analyzer.analyze(CLICK)
    assert m["matches_pinned_commit"], "click/ is not checked out at factory.config.BASE_COMMIT"
    assert {"Choice", "IntRange", "FloatRange", "Path", "DateTime", "File", "Tuple"} <= set(m["param_types"])
    assert m["public_api"]["Option"] == "core"
    assert any(d.startswith("option(") for d in m["decorators"])
    assert m["tests"]["total_test_functions"] > 100
    size = len(json.dumps(m, indent=1))
    assert size < 15_000 * 4, f"repo map is {size} chars, over the ~15k token budget"
