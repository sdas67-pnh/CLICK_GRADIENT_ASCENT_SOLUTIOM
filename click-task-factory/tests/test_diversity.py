"""Tests for the k-means selector (offline, seeded)."""

from __future__ import annotations

import pytest

from factory.diversity import Candidate, select_diverse

IDEAS = [
    ("duration-type", "parsing", "Add a Duration parameter type that parses strings like 1h30m into a timedelta with min and max bounds."),
    ("size-type", "parsing", "Add a ByteSize parameter type that parses 10KB or 2MiB into an integer number of bytes."),
    ("exclusive-options", "cross_param_rule", "Options declare exclusive_with so that two mutually exclusive options cannot be given together."),
    ("requires-options", "cross_param_rule", "Options declare requires so that one option needs another option to also be provided."),
    ("command-aliases", "dispatch", "Group commands accept aliases so rm resolves to remove; help lists each alias next to the command."),
    ("group-alias-prefix", "dispatch", "Groups resolve a unique command name prefix as an alias; ambiguous prefix lists matching commands."),
    ("help-sections", "output_format", "Commands accept section to group the help listing under headings such as Admin, in definition order."),
    ("help-epilog-table", "output_format", "Help output renders an examples table below the options with aligned columns."),
    ("choice-prefix", "modify_existing", "Choice accepts allow_prefix so a unique prefix of a choice selects it; exact match wins."),
    ("choice-aliases", "modify_existing", "Choice accepts a mapping of aliases to canonical values while keeping existing behaviour."),
]


def _cands(**valid_overrides):
    return [Candidate(task_id=t, text=x, category=c, score=1.0, valid=valid_overrides.get(t, True))
            for t, c, x in IDEAS]


def test_selects_k_and_is_deterministic():
    a = select_diverse(_cands(), k=5)
    b = select_diverse(_cands(), k=5)
    assert len(a.selected) == 5 and len(set(a.selected)) == 5
    assert a.selected == b.selected


def test_invalid_never_selected():
    sel = select_diverse(_cands(**{"duration-type": False, "command-aliases": False}), k=5)
    assert "duration-type" not in sel.selected and "command-aliases" not in sel.selected


def test_too_few_valid_raises():
    with pytest.raises(ValueError):
        select_diverse(_cands()[:4], k=5)


def test_reports_metrics():
    sel = select_diverse(_cands(), k=5)
    assert 0.0 <= sel.max_pairwise_similarity <= 1.0
    assert sel.silhouette is not None
    assert set(sel.coords_2d) == {t for t, _, _ in IDEAS}


def test_select_by_category_one_per_category_with_rules():
    from factory.diversity import Candidate, select_by_category
    c = [Candidate("a1", "parse a duration value", "parsing", 0.9), Candidate("a2", "parse json text", "parsing", 0.95),
         Candidate("b1", "group alias dispatch", "dispatch", 0.8), Candidate("b2", "group default command", "dispatch", 0.7),
         Candidate("c1", "help section output", "output_format", 0.5)]
    sel = select_by_category(c, k=3, fixes={"a2": 1}, exclude={"b1"})
    assert sorted(sel.selected) == ["a1", "b2", "c1"]   # a2 has a manual fix, b1 excluded by a human
    import pytest
    with pytest.raises(ValueError):
        select_by_category(c, k=4)


def test_topics_are_named_and_deterministic():
    from factory.diversity import Candidate, topics
    c = [Candidate(f"x{i}", txt, "c", 1.0) for i, txt in enumerate(
        ["json decode value json loads", "json decoder python json", "group subcommand default group",
         "group subcommand case group", "help section record help", "help record section output"])]
    a, b = topics(c, k=3), topics(c, k=3)
    assert a == b
    assert a["assignment"]["x0"] == a["assignment"]["x1"] != a["assignment"]["x2"]
    assert all(len(w) == 5 for w in a["topic_terms"].values())
