# Coding Task Factory for click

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

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:f9590596c8f6b05b0d7022106fe3a13d6df25b3e3cd943d020abb8b11b588dcd -->

## Setup

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:789c88b08ab4f77fbd7af16cabae763617f9232dc09a7a74f1b60224f7061126 -->

Python 3.11+ and Linux with `bwrap` (bubblewrap, including user and network namespaces) are required to execute generated examples and tests. These checks fail closed if isolation cannot start. They run without provider credentials or network access, with only runtime directories and a temporary workspace visible.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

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

4. Free local checks: the oracle pre-check, flakiness (3 runs + 3 runs), mutation score and patch coverage.
5. Selection: one task per category (`evidence/selection.json`).
6. `evidence/report.md`.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:61c78105a67601f9e2ffa30a4abdcb3736abf7dc23034ffcf05ae10590db5e1f -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:b3d62ada64969f4c1dd3d03c68c336d241a708e782050e2394e15057eb36eeb7 -->

Replay uses the saved specs. The checked-in Harbor and local results lack input fingerprints and are historical;
rerun validation before selecting tasks. Forced replay can regenerate the two v2 candidates
`click-argument-show-default` and `click-option-max-count`; the other eight need new model calls.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:c09e8cebc36c47e9adbaa457b8ff0d23866025d9a49dcdad5b485a15523be469 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:f484a216a2974adfceef6f0a3c4bf54b75be72237e7010d87d43b4af3315987c -->

Without `--replay`, the same command calls the LLM only for missing outputs, using the budget limits in `.env`
(`FACTORY_BUDGET_USD`, `FACTORY_TOKEN_BUDGET`). Calls sharing a cache serialize budget checks and ledger writes.
Costs use configured rates and estimated input tokens; provider pricing changes or a billed request whose response
is lost can exceed the estimate. Options include `--id <candidate>` (repeatable), `--no-quality`, and `--n 5`.

<!-- /coderabbit-ai-generated:v1 -->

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

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:79c1e57e14769e2cc4086ce7d551db33c04411c14b841990c05ca0e5524e04cc -->

Reproduce (Linux or WSL2 with Docker, Harbor 0.25.x on PATH):

```bash
pip install "harbor==0.25.*"
python scripts/build_harbor_tasks.py --out tasks --p2p evidence/harbor/pass_to_pass.json click-json-type
python scripts/run_harbor_validation.py --task tasks/click-json-type --agent nop --out evidence/harbor/harbor_out
python scripts/run_harbor_validation.py --task tasks/click-json-type --agent oracle --out evidence/harbor/harbor_out
```

Run oracle twice more for the repeat checks. The wrapper records the package fingerprints alongside each Harbor job;
`record_harbor_results.py` requires these records and rejects mixed inputs. The checked-in Harbor matrix predates
fingerprints and remains historical evidence; new runs are required to establish validity for current artifacts.

<!-- /coderabbit-ai-generated:v1 -->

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
