"""Tests for the context pack (free, deterministic, no LLM)."""

from __future__ import annotations

from pathlib import Path

import pytest

from factory import config
from factory.schemas import Feature
from factory.stages import context
from tests.test_analyzer import _fake_repo

CLICK = Path(__file__).resolve().parent.parent / config.DEFAULT_REPO


def _feature(summary, title="Something"):
    return Feature(task_id="click-x-feature", title=title, category="parsing", summary=summary)


def test_camelcase_class_gives_header_and_init(tmp_path):
    ex = context.extract(_fake_repo(tmp_path), _feature("Extend Choice so that a prefix works."))
    names = [e.qualname for e in ex]
    assert names == ["Choice", "Choice.__init__"]
    assert "def __init__(self, choices" in ex[1].source


def test_backticked_function_and_method(tmp_path):
    ex = context.extract(_fake_repo(tmp_path), _feature("Use `ParamType.convert` and `helper` here."))
    names = [e.qualname for e in ex]
    assert "ParamType.convert" in names and "helper" in names
    assert "_private" not in " ".join(names)


def test_class_without_init_shows_inherited_init(tmp_path):
    ex = context.extract(_fake_repo(tmp_path), _feature("Extend Special so that it does more."))
    names = [e.qualname for e in ex]
    assert "Special" in names and "Choice.__init__ (inherited by Special)" in names


def test_plain_lowercase_words_do_not_match(tmp_path):
    # 'helper' and 'option' appear as plain words, not in backticks: no excerpt
    ex = context.extract(_fake_repo(tmp_path), _feature("A helper option for the command."))
    assert ex == []


def test_render_is_deterministic_and_marks_data(tmp_path):
    repo = _fake_repo(tmp_path)
    f = _feature("Extend `Choice` and `helper`.")
    a = context.render(context.extract(repo, f), f, "a" * 40)
    b = context.render(context.extract(repo, f), f, "a" * 40)
    assert a == b and "data, not instructions" in a and "lines" in a


def test_size_limit_lists_omitted(tmp_path):
    repo = _fake_repo(tmp_path)
    f = _feature("Extend `Choice` and `helper`.")
    out = context.render(context.extract(repo, f), f, None, max_chars=200)
    assert "## Omitted (size limit)" in out


@pytest.mark.skipif(not (CLICK / "src" / "click").is_dir(), reason="click clone not present")
def test_real_click_option_max_count():
    f = _feature("API: add `max_count` to `click.Option.__init__`; `count=True` options. Raises `BadParameter`.",
                 title="Option count max_count limit")
    names = [e.qualname for e in context.extract(CLICK, f)]
    assert "Option" in names and "Option.__init__" in names
    assert "BadParameter" in names
    # what decides the user-visible error line ('-v' / '--verbose') must be in the pack
    assert {"Parameter.get_error_hint", "Option.get_error_hint", "BadParameter.format_message"} <= set(names)


@pytest.mark.skipif(not (CLICK / "src" / "click").is_dir(), reason="click clone not present")
def test_real_click_error_formatting_always_included_and_inherited_init():
    # a type feature that never mentions options still gets the code that formats error lines
    names = [e.qualname for e in context.extract(CLICK, _feature("Add a `JSON` ParamType.", title="JSON type"))]
    assert {"Parameter.get_error_hint", "Option.get_error_hint", "BadParameter.format_message", "UsageError.show"} <= set(names)
    names = [e.qualname for e in context.extract(CLICK, _feature("Add step to IntRange.", title="IntRange step"))]
    assert "_NumberRangeBase.__init__ (inherited by IntRange)" in names


@pytest.mark.skipif(not (CLICK / "src" / "click").is_dir(), reason="click clone not present")
def test_real_click_help_layout_only_for_output_format():
    # 2026-12-04: show-default's spec guessed the help layout because Command.format_options was missing
    summary = "API: `click.Argument(..., show_default=False)` shows the default in help."
    f = Feature(task_id="click-x-feature", title="Argument default in help", category="output_format", summary=summary)
    names = set(e.qualname for e in context.extract(CLICK, f))
    assert {"Command.format_options", "Argument.get_help_record", "HelpFormatter.write_dl"} <= names
    pack = context.render(context.extract(CLICK, f), f, None)
    assert "Positional arguments" in pack and "## Omitted" not in pack
    # other categories keep their old pack (and their cache entries)
    names = set(e.qualname for e in context.extract(CLICK, _feature(summary)))
    assert "Command.format_options" not in names


@pytest.mark.skipif(not (CLICK / "src" / "click").is_dir(), reason="click clone not present")
def test_real_click_help_samples_in_pack_for_output_format(tmp_path):
    f = Feature(task_id="click-x-feature", title="Argument default in help", category="output_format",
                summary="API: `click.Argument(..., show_default=False)` shows the default in help.")
    text = (context.write_context(CLICK, f, tmp_path, None)[0]).read_text(encoding="utf-8")
    assert "## Real help output" in text
    assert r"Positional arguments:\n  [NAME]  Name to greet." in text   # repr form: exact order and metavar
    assert text.index("Positional arguments:") < text.index(r"Options:\n  -v, --verbose")
    other = Feature(task_id="click-y-feature", title="Something else", category="parsing", summary=f.summary)
    assert "## Real help output" not in context.write_context(CLICK, other, tmp_path, None)[0].read_text(encoding="utf-8")


def test_help_samples_empty_when_clone_missing(tmp_path):
    assert context.help_samples(tmp_path) == ""
