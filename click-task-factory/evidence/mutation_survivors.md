# Surviving mutants: human review (selected five)

Date: 2026-12-05. Source: `evidence/mutation_local.json` (mutants only on lines the reference patch adds; a mutant
"survives" when every blind test still passes). Each survivor was read in the patched code. The non-trivial ones were
also run against click's own suite (`-m "not stress"`), which becomes `pass_to_pass` in Harbor. Script:
scratchpad `survivor_suite.py` (fresh LF copy at cf19179, one mutant at a time).

**Totals:** 17 survivors. 8 equivalent (no behaviour change), 5 killed by click's own suite, 3 real gaps in the blind
tests, 1 gap in click's own pre-existing tests (not ours).

| Task | Line | Mutant | Verdict | Why |
|---|---|---|---|---|
| group-default-command | core.py 1728 | annotation -> pass | equivalent | class-level type annotation, no runtime effect |
| group-default-command | core.py 2018 | drop `not` (resilient_parsing) | killed by click suite | `test_shell_completion.py::test_group` |
| group-default-command | core.py 2023 | `and` -> `or` | equivalent | no-args / no-default case already raised at line 2015; base `parse_args` applies the same guard |
| option-disjoint-values | core.py 3052 | annotation -> pass | equivalent | type annotation only |
| option-disjoint-values | core.py 1395 | `> 1` -> `> 2` | **real gap** | spec states the "matches more than one option" `TypeError`; no blind test triggers it |
| option-disjoint-values | core.py 1418 | `or` -> `and` | equivalent | an empty side gives an empty overlap, so no error either way |
| intrange-floatrange-step | types.py 641 | annotation -> pass | equivalent | type annotation only |
| intrange-floatrange-step | types.py 686 | statement -> pass | killed by click suite | `test_FloatRange.py::test_range` |
| intrange-floatrange-step | types.py 686 | `1` -> `2` | killed by click suite | `test_IntRange.py::test_range` |
| intrange-floatrange-step | types.py 687 | `and` -> `or` | gap in click's own tests | clamping an in-range value; the same line exists in base click (`if max is not None and gt_max`) and click's suite does not test it either |
| intrange-floatrange-step | types.py 688 | `1` -> `2` | killed by click suite | `test_IntRange.py::test_range` |
| intrange-floatrange-step | types.py 784 | `min_open=False` -> `True` | killed by click suite | `test_commands.py::test_other_command_invoke_with_defaults` |
| intrange-floatrange-step | types.py 789 | `step <= 0` -> `step <= 1` | **real gap** | `step=1` is valid per spec but untested |
| intrange-floatrange-step | types.py 851 | statement -> pass | equivalent | `super().__init__` already set `self.step = None` |
| argument-show-default | core.py 3712 | annotation -> pass | equivalent | type annotation only |
| argument-show-default | core.py 3719 | default `False` -> `True` | **real gap** | spec signature says `show_default=False`; no test builds an argument without passing it |
| json-type | types.py 527 | `return "JSON"` -> pass | equivalent | click falls back to `type.name.upper()`, which is also `JSON` |

**Effective scores** (equivalent mutants removed, click-suite kills counted, because Harbor runs both):

| Task | Reported | Effective |
|---|---|---|
| group-default-command | 21/24 = 0.875 | 22/22 = 1.00 |
| option-disjoint-values | 40/43 = 0.93 | 40/41 = 0.98 |
| intrange-floatrange-step | 38/46 = 0.83 | 42/44 = 0.95 (1 of the 2 misses is click's own gap) |
| argument-show-default | 10/12 = 0.83 | 10/11 = 0.91 |
| json-type | 5/6 = 0.83 | 5/5 = 1.00 |

The 3 real gaps are small edge cases; each could be closed with one added test (a hand edit, to be logged in
`docs/manual_fixes.md` if done).

Update 2026-12-05 (checks now use click's pyproject.toml): option-disjoint-values 39/43 = 0.907. One more survivor,
core.py line 1396 `raise TypeError(...)` -> pass: the same untested "matches more than one option" rule as line 1395.
