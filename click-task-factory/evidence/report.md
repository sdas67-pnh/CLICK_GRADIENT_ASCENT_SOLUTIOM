# Evidence report: Coding Task Factory (pallets/click)

Generated 2026-12-06 17:29 UTC by `python -m factory.run report` (free, from files on disk).

- Repository: `https://github.com/pallets/click.git` at tag `8.5.1`, base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- Main model: `openai/gpt-6-luna`; automatic backup: `google/gemini-3.8-flash` (details: `docs/models_used.md`)
- **Validity is decided only by Docker/Harbor (nop = 0.0, oracle = 1.0).** Harbor results are included where present.

## 1. Selected tasks

| # | Task | Category | Mutation score | Patch coverage | Leak check | Manual fixes | Valid (source) |
|---|---|---|---|---|---|---|---|
| 1 | `click-group-default-command` | dispatch | 0.88 | 0.93 | GREEN | 1 | yes (harbor) |
| 2 | `click-option-disjoint-values` | cross_param_rule | 0.91 | 0.94 | GREEN | 0 | yes (harbor) |
| 3 | `click-intrange-floatrange-step` | modify_existing | 0.83 | 0.93 | GREEN | 0 | yes (harbor) |
| 4 | `click-argument-show-default` | output_format | 0.83 | 1.00 | YELLOW | 0 | yes (harbor) |
| 5 | `click-json-type` | parsing | 0.83 | 1.00 | GREEN | 0 | yes (harbor) |

Selection rule, in order: valid (Harbor if present, else local checks); not excluded by a human decision; fewest manual fixes; highest mutation score; least similar to the others.
Highest cosine similarity (TF-IDF) between two selected specs: 0.15.
- Excluded by a human decision: `click-group-case-insensitive`: User decision 2026-12-04: leak check YELLOW. Base click already does case-insensitive command lookup via Context token_normalize_func, so judges may not see it as new. group-default-command (GREEN) takes the dispatch slot.
- Independent unsupervised check (NMF topics, readable by their top words): the selected tasks cover **5 of 5** topics.
  - t0 (option, value, multiple, multiple true, click): `click-option-disjoint-values`, `click-option-max-count`, `click-option-one-of-group`, `click-option-split`
  - t1 (group, selected, subcommand, registered, dispatch): `click-group-case-insensitive`, `click-group-default-command`
  - t2 (record, section, help record, argument help, help): `click-argument-show-default`, `click-command-sort-options`
  - t3 (json, click json, cli value, loads, json loads): `click-json-type`
  - t4 (step, step validation, range, floatrange, intrange): `click-intrange-floatrange-step`
- k-means baseline: sidelined (off by default; it never decided the selection and its clusters are weak on these specs). Set `FACTORY_KMEANS_BASELINE=1` to include it.

## 2. All candidates

| Task | Category | Tests (fail_to_pass) | Local nop: all fail | Local oracle | Flake (3+3 runs) | Mutation | Coverage | Leak | Manual fixes | Harbor nop / oracle |
|---|---|---|---|---|---|---|---|---|---|---|
| `click-argument-show-default` | output_format | 12 | yes | 12/12 | stable | 0.83 | 1.00 | YELLOW | 0 | 0.00 / 1.00 |
| `click-command-sort-options` | output_format | 6 | yes | 6/6 | stable | 0.78 | 1.00 | GREEN | 2 | pending |
| `click-group-case-insensitive` | dispatch | 8 | yes | 8/8 | stable | 0.90 | 1.00 | YELLOW | 0 | pending |
| `click-group-default-command` | dispatch | 15 | yes | 15/15 | stable | 0.88 | 0.93 | GREEN | 1 | 0.00 / 1.00 |
| `click-intrange-floatrange-step` | modify_existing | 12 | yes | 12/12 | stable | 0.83 | 0.93 | GREEN | 0 | 0.00 / 1.00 |
| `click-json-type` | parsing | 10 | yes | 10/10 | stable | 0.83 | 1.00 | GREEN | 0 | 0.00 / 1.00 |
| `click-option-disjoint-values` | cross_param_rule | 12 | yes | 12/12 | stable | 0.91 | 0.94 | GREEN | 0 | 0.00 / 1.00 |
| `click-option-max-count` | modify_existing | 12 | yes | 12/12 | stable | 0.88 | 0.91 | GREEN | 2 | pending |
| `click-option-one-of-group` | cross_param_rule | 11 | yes | 11/11 | stable | 0.95 | 1.00 | GREEN | 1 | pending |
| `click-option-split` | parsing | 10 | yes | 10/10 | stable | 0.83 | 0.89 | GREEN | 1 | pending |

How each local check works: `scripts/oracle_precheck.py` (solution applied to a temp copy, blind tests must all pass), `scripts/flake_check.py` (3 oracle + 3 nop runs, PYTHONHASHSEED 0/1/2), `scripts/mutation_check.py` (AST mutants on lines the patch adds; plan target >= 0.8, reject < 0.6; survivors can be equivalent mutants), leak check against click `main` and GitHub issues/PRs (`evidence/leak_check.json`).

## 3. Generation attempts and repairs

| Task | Spec attempts | Solution attempts | Tests attempts |
|---|---|---|---|
| `click-argument-show-default` | 1 | 2 | 1 |
| `click-command-sort-options` | 1 | 1 | 1 |
| `click-group-case-insensitive` | 1 | 1 | 1 |
| `click-group-default-command` | 1 | 3 | 1 |
| `click-intrange-floatrange-step` | 1 | 2 | 1 |
| `click-json-type` | 1 | 2 | 1 |
| `click-option-disjoint-values` | 1 | 1 | 1 |
| `click-option-max-count` | 1 | 1 | 1 |
| `click-option-one-of-group` | 1 | 1 | 1 |
| `click-option-split` | 2 | 1 | 1 |

Every attempt's problems are kept in each candidate's `spec_lint.json`, `solution/solution_report.json` and `tests/tests_report.json`.

## 4. Blind vs non-blind tests

The test agent writes tests from the spec only (blind). Experiment T30: the same agent was also given the reference solution (non-blind). Oracle-failing tests were removed in both arms before scoring.

- Mutation score, all 10 candidates: blind **197/231**, non-blind **195/231**.
- Tests valid with the solution on the first try: blind 6/10 (T29), non-blind 7/10 (T30).
- Seeing the solution did not give stronger tests; both arms miss the same mutants on 8 of 10 candidates.

## 5. Manual fixes (every hand edit to generated output)

| Date | Task | File | What was changed | Why |
| --- | --- | --- | --- | --- |
| 2026-12-03 | click-option-max-count | candidates/click-option-max-count/feature.json | Error example in `summary`: `Invalid value for '-v':` -> `Invalid value for '-v' / '--verbose':` | The ideator's line was wrong; spec writers copied it (T12, T13). Real output checked against the pinned click clone. |
| 2026-12-04 | click-command-sort-options | tests/test_feature.py, tests/fail_to_pass.json | Removed test `test_no_options_section_is_added_when_no_help_records_exist` | Test bug: declares `--hidden` but its callback takes no argument, so it crashes with TypeError. Found by the local oracle pre-check (T29). |
| 2026-12-04 | click-option-max-count | tests/test_feature.py, tests/fail_to_pass.json | Removed test `test_option_signature_exposes_max_count_with_none_default` | Test bug: compares the annotation to the type `int \| None`; click uses `from __future__ import annotations`, so it is the string `'int \| None'`. |
| 2026-12-04 | click-option-one-of-group | tests/test_feature.py, tests/fail_to_pass.json | Removed test `test_existing_parse_error_takes_precedence_over_group_error` | Test bug: guessed existing click text `No such option: --unknown`; real 8.5.1 text is `No such option '--unknown'.` and the spec does not state it. |
| 2026-12-04 | click-option-split | instruction.md, tests/test_feature.py, tests/fail_to_pass.json | Removed Behaviour rule 8 (prompt input is split), renumbered 9-10 to 8-9; removed test `test_splits_value_entered_at_option_prompt` | Not feasible in scope: in base click 8.5.1, `multiple=True` + `prompt=True` already fails ("Value must be an iterable"). The solution did not implement it. tests_report.json's instruction sha256 is now stale for this candidate. |
| 2026-12-04 | click-group-default-command | tests/test_feature.py, tests/fail_to_pass.json | Added 5 tests written from spec Behaviour rules 5, 7 and 9 (default overrides invoke_without_command's no_args_is_help default; explicit no_args_is_help=False selects the default; default_command=None keeps no-args help, invoke_without_command, and explicit subcommands unchanged). 10 -> 15 tests. | Mutation score 0.75 was below the 0.8 target; these spec rules had no test. Chosen by looking at surviving mutants (so not strictly blind), but every assertion follows a spec sentence. New score 0.875; nop 15/15 fail, oracle 15/15 pass, stable over 3 runs. tests_report.json is now stale for this candidate. |
| 2026-12-05 | click-command-sort-options | tests/test_feature.py, tests/fail_to_pass.json | Removed test `test_options_with_the_same_first_string_keep_declaration_order` (7 -> 6 tests). Spec rule 3 kept. | The test declares `--same` on two options; click 8.5.1 warns "The parameter --same is used more than once" and click's pyproject sets `filterwarnings = error`, so it fails for EVERY solution (ours included) when run from click's root, as in Harbor. Found by independent-solution grading (T31b); the old oracle pre-check missed it (no pyproject.toml in its temp copy, now fixed). tests_report.json is now stale for this candidate. |

## 6. Cost

Total spent on LLM calls (ledger): **$1.0202** (cap `FACTORY_BUDGET_USD`). Re-running from the cache (`--replay`) costs $0.

| Stage | Calls | Tokens in | Tokens out | USD |
|---|---|---|---|---|
| ideator | 6 | 45863 | 112627 | 0.0000 |
| probe | 4 | 165 | 421 | 0.0014 |
| reader | 23 | 69357 | 29268 | 0.0108 |
| smoke | 2 | 44 | 103 | 0.0003 |
| solution | 70 | 1989067 | 375964 | 0.6740 |
| spec | 37 | 293083 | 162110 | 0.1182 |
| spec_review | 1 | 1945 | 48000 | 0.1926 |
| tests | 21 | 131987 | 64834 | 0.0228 |

| Model | Calls | USD |
|---|---|---|
| `google/gemini-3.8-flash` | 5 | 0.1346 |
| `openai/gpt-6-luna` | 117 | 0.1614 |
| `openai/gpt-6.1-terra` | 12 | 0.2294 |
| `openai/gpt-6.2-sol` | 7 | 0.2122 |
| `perplexity/deepseek-v4-pro-0813` | 1 | 0.1926 |
| `perplexity/deepseek-v4.1-flash` | 14 | 0.0000 |
| `perplexity/glm-5.3` | 1 | 0.0009 |
| `perplexity/glm-5.3-flash` | 7 | 0.0891 |

Per task (best effort: a ledger row counts for a task when its cached prompt names that task; experiments and comparisons are included):

| Task | Calls | Tokens | USD |
|---|---|---|---|
| `click-argument-show-default` | 21 | 497546 | 0.1608 |
| `click-command-sort-options` | 12 | 244170 | 0.0393 |
| `click-group-case-insensitive` | 9 | 129586 | 0.0282 |
| `click-group-default-command` | 14 | 326329 | 0.0942 |
| `click-intrange-floatrange-step` | 17 | 226463 | 0.0826 |
| `click-json-type` | 19 | 269426 | 0.0789 |
| `click-option-disjoint-values` | 11 | 224090 | 0.0872 |
| `click-option-max-count` | 17 | 336998 | 0.1132 |
| `click-option-one-of-group` | 9 | 142745 | 0.0338 |
| `click-option-split` | 12 | 204541 | 0.0407 |
| `(not attributed)` | 23 | 722944 | 0.2613 |

## 7. Last run (observability)

Run `20261206T172905Z` started 2026-12-06T17:29:05+00:00 with {'ids': [], 'replay': True, 'force': False, 'quality': False, 'n': 5}. Finished in 7.0 s, spent $0.000000, cache {'hits': 0, 'misses': 0, 'saved_usd': 0.0, 'fallbacks': 0, 'replay_repair_matches': 0, 'retries': 0}.

Stages kept from disk: 30. Stages run: 0.

| Step | Detail | Status | Seconds | USD |
|---|---|---|---|---|
| local_results |  | ok | 0.37 | 0.000000 |
| select |  | ok | 6.59 | 0.000000 |

Full event stream: `evidence/run_log.jsonl`. Every paid LLM call: `cache/ledger.jsonl` (stage, model, tokens, USD, latency, retries).

## 8. Limits

- Local checks ran on Windows with the pinned clone; final evidence must come from Docker/Harbor (Linux).
- Mutation testing uses our own small AST mutator, not mutmut; only lines added by the reference patch are mutated.
- The leak check is a dated snapshot of click `main` and a keyword search of GitHub issues/PRs.
- Replay mode reproduces the pipeline's own output; the hand fixes in section 5 are applied on top and documented.
