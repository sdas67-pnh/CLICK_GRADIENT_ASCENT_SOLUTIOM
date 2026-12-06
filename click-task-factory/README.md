# Coding Task Factory for pallets/click

Innodata AI Hackathon, Track 1. This pipeline reads [pallets/click](https://github.com/pallets/click) at a pinned
commit and produces feature-development tasks for coding agents. Each task has a spec, a reference solution and
hidden tests. The tests are written **blind**, from the spec alone. A task counts as valid only when Docker/Harbor
scores it **nop = 0.0** (empty answer) and **oracle = 1.0** (reference solution). No LLM decides whether a task is valid.

- Target: click `8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (BSD-3-Clause)
- Output: 10 candidates in `candidates/`, the 5 selected tasks packaged for Harbor in `tasks/` (all 5 valid:
  nop 0.0, oracle 1.0), and `evidence/report.md`
- Design decisions: `docs/technical.md`. Diagrams: `docs/architecture_diagram.md`.

## Documents: where to start

| If you are... | Read |
|---|---|
| running the Harbor tasks | "Validation in Docker" below |
| a judge or reviewer | this file, `evidence/report.md` (results), `docs/technical.md` (design and decisions) |
| changing the pipeline | `docs/technical.md`, `docs/models_used.md`, `docs/manual_fixes.md` |

## Setup

Python 3.11+ (developed on 3.14; the 184 offline tests also pass on 3.11).

```bash
git clone <this repo> && cd <this repo>
git clone https://github.com/pallets/click.git click
git -C click checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
python -m pip install -r requirements.txt
cp .env.example .env      # only needed for NEW paid LLM calls; replay mode needs no key
```

## One command

```bash
python -m factory.run run --replay
```

This runs the whole pipeline from the response cache (`cache/`). It costs **$0** and needs no API key:

1. `analyze`: build `repo_map.json` from click's source with `ast` (free).
2. `ideate`: propose candidate features (LLM). Runs only when `candidates/` is empty.
3. For each candidate:
   - `spec`: a reader model turns real click source into `facts.md`, a writer turns that into `instruction.md`, then lint and a fact check run against the real clone (LLM).
   - `solution`: the reference `solution.patch`, checked locally against the spec's examples and click's own suite (LLM).
   - `tests`: **blind** hidden tests from `instruction.md` only. They must all fail on unmodified click (LLM).

   Each of these steps is skipped when its output already exists. `--force` regenerates it, which costs money unless the answer is cached and overwrites documented manual fixes.

   **Replay note:** the pipeline has two spec flows. 8 of the 10 specs (including all five selected tasks) use the
   one-call flow (`prompt_version: v1` in each `spec_lint.json`); 2 use the two-call reader -> writer flow (v2),
   which is the default (test T25). `--replay` reuses the saved specs, so the command above works and gives the same
   five. `--replay --force` rebuilds the two v2 candidates (`click-argument-show-default`, `click-option-max-count`)
   from the cache; for the other eight it stops with `NotInCache`, because their cached answers are for the v1 flow.
   Rebuilding them with v2 needs new paid calls (without `--replay`).
4. Free local checks: the oracle pre-check, flakiness (3 runs + 3 runs), mutation score and patch coverage.
5. Selection: one task per category (`evidence/selection.json`).
6. `evidence/report.md`.

Without `--replay`, the same command calls the LLM only for missing outputs, under the hard caps in `.env`
(`FACTORY_BUDGET_USD`, `FACTORY_TOKEN_BUDGET`). Useful options: `--id <candidate>` (repeatable), `--no-quality`,
`--n 5`.

Single stages: `python -m factory.run <analyze|ideate|spec|solution|tests|context|compare|lint-spec|select|report> --help`.

## Validation in Docker (Harbor 0.25.x)

The 5 selected tasks are packaged as Harbor tasks in `tasks/<id>/` and **all 5 are valid in Harbor 0.25.0**
(Docker, 2026-12-06):

| Task | nop | oracle | repeat oracle runs | regression tests failed |
|---|---|---|---|---|
| `click-group-default-command` | 0.0 (0/15) | 1.0 (15/15) | 1.0, 1.0 | 0 of 2434 |
| `click-option-disjoint-values` | 0.0 (0/12) | 1.0 (12/12) | 1.0, 1.0 | 0 of 2434 |
| `click-intrange-floatrange-step` | 0.0 (0/12) | 1.0 (12/12) | 1.0, 1.0 | 0 of 2434 |
| `click-argument-show-default` | 0.0 (0/12) | 1.0 (12/12) | 1.0, 1.0 | 0 of 2434 |
| `click-json-type` | 0.0 (0/10) | 1.0 (10/10) | 1.0, 1.0 | 0 of 2434 |

Each task folder (layout copied from `harbor init -t <name> --verifier-mode shared`):

```
tasks/<id>/
  instruction.md            the spec: the only file the agent sees
  task.toml                 repo, base_commit (40 chars), license, timeouts
  environment/Dockerfile    python:3.12-slim + git + less; click cloned at base_commit; pip install -e . pytest
  solution/solve.sh         oracle: git apply /solution/solution.patch
  tests/test.sh             verifier: copies test_feature.py into click/tests and runs tests/grade.py
  tests/fail_to_pass.json   the feature tests
  tests/pass_to_pass.json   click's own tests that pass at base_commit (2434, stress tests excluded)
```

Reward (hackathon rule, in `tests/grade.py`): any `pass_to_pass` test fails -> 0.0; otherwise the share of
`fail_to_pass` tests that pass. One pytest run from click's root, so click's `pyproject.toml` applies.

Reproduce (Linux or WSL2 with Docker, Harbor 0.25.x on PATH):

```bash
pip install "harbor==0.25.*"
harbor run -p tasks/click-json-type -a nop    -k 1 -o harbor_out --no-delete -y   # 0.0
harbor run -p tasks/click-json-type -a oracle -k 1 -o harbor_out --no-delete -y   # 1.0
```

Rebuild the folders: `python3 scripts/build_harbor_tasks.py --out tasks --p2p evidence/harbor/pass_to_pass.json <ids>`
(run on Linux so files keep LF endings). Record results: `python scripts/record_harbor_results.py
evidence/harbor/matrix.tsv` writes `evidence/<id>/run_result.json`; `python -m factory.run report` then marks the
tasks `valid (harbor)`. Every run: `evidence/harbor_matrix.md`; raw Harbor logs: `evidence/harbor/harbor_out/`.

## Observability and logs

- `evidence/run_log.jsonl`: one JSON line per pipeline step (run_id, task, stage, status, seconds, USD).
- `cache/ledger.jsonl`: one line per paid LLM call (stage, model, tokens, USD, latency, retries).
- `cache/<key>.json`: the full prompt and reply of every LLM call (audit trail).
- Per-candidate stage reports (attempts and problems on each attempt), `evidence/<id>/local_result.json`.
- `evidence/report.md` section 7 shows the last run's time and cost per step.

Details and queries: `docs/technical.md` section 6.

## Layout

```
factory/            pipeline code (llm.py = the only LLM gateway: cache, replay, ledger, budget caps)
  stages/           analyzer, ideator, context pack, reader, spec (+ lint, fact check), solution, tests agent
  pipeline.py       local results + category-first selection     report.py   evidence report
prompts/            versioned prompts (old versions are kept so the cache stays valid)
candidates/<id>/    feature.json, instruction.md, solution/solution.patch, tests/test_feature.py, fail_to_pass.json
scripts/            oracle_precheck.py, flake_check.py, mutation_check.py, nonblind_tests_experiment.py,
                    build_harbor_tasks.py, record_harbor_results.py (Harbor packaging + results)
evidence/           report.md, selection.json, local results, leak check, blind-vs-non-blind experiment
cache/              cached LLM responses + spend ledger (replay mode)
docs/               technical.md, models_used.md, manual_fixes.md, architecture_diagram.md
tests/              offline unit tests: python -m pytest
compare/            spec-writing comparison runs (evidence for the reader -> writer decision, T25)
experiments/        blind vs non-blind test experiment (T30; summary in evidence/blind_vs_nonblind.json)
tasks/              the 5 Harbor task packages (validated: nop 0.0, oracle 1.0)
```

## Models

Main: `openai/gpt-6-luna`. Automatic backup: `google/gemini-3.8-flash` (via Perplexity), used when OpenAI is
unavailable. Any stage can be switched with `FACTORY_MODEL_<STAGE>`. See `docs/models_used.md`.

## Honesty notes

- Every hand edit to generated output is listed in `docs/manual_fixes.md` and in the report.
- Replay reuses the pipeline's own saved output. The documented manual fixes are applied on top of it.
  A full rebuild from cache (`--replay --force`) works for the two v2-spec candidates only (see "Replay note" above).
- Never commit `.env`. API keys are read from the environment only and are never logged.
