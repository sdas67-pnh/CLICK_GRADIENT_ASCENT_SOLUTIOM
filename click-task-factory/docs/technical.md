# Technical document: Coding Task Factory (pallets/click)

Companion to `README.md` (how to run) and `evidence/report.md` (results). This file explains how the pipeline is
built and why.

## 1. Goal and the core rule

Generate feature tasks for coding agents from a real repository. Each task is a spec (`instruction.md`), a
reference solution and hidden tests. The core rule: **LLMs generate; Docker judges.** A task is valid only when
Harbor scores the empty answer 0.0 (nop) and the reference solution 1.0 (oracle). No model output and no local
check can mark a task valid. Local checks only decide what is worth sending to Docker.

## 2. Pipeline

| Stage | Module | LLM? | Output |
|---|---|---|---|
| Analyzer | `factory/stages/analyzer.py` | no (ast) | `repo_map.json`: public API, param types, decorators, test counts |
| Ideator | `factory/stages/ideator.py` | yes | `candidates/<id>/feature.json`, at least 2 ideas per category |
| Context pack | `factory/stages/context.py` | no (ast + one subprocess) | `context.md`: real source of the classes the idea names, click's error-formatting code, and for help-output features the help-layout code plus **real rendered `--help` output** |
| Reader | `factory/stages/reader.py` | yes | `facts.md`: current API, exact error text, behaviour that must stay, corrections to the idea |
| Spec writer | `factory/stages/spec.py` + `spec_lint.py` + `factcheck.py` | yes + rules | `instruction.md`. Lint checks sections, exact error messages and no test names. A fact check asks the real click what it prints. One repair round. |
| Solution agent | `factory/stages/solution.py` | yes | `solution/solution.patch`, written as SEARCH/REPLACE edits under `src/click/` only. Checked locally against the spec's examples and click's suite (stress tests excluded). Up to 2 repair rounds. |
| Blind test agent | `factory/stages/tests_agent.py` | yes | `tests/test_feature.py` + `fail_to_pass.json`, from the spec and the public API only. Every test must fail on unmodified click. |
| Local checks | `scripts/*.py` via `factory/pipeline.py` | no | oracle pre-check, flakiness, mutation score, patch coverage |
| Selection | `factory/diversity.py` | no | `evidence/selection.json`: one task per category |
| Report | `factory/report.py` | no | `evidence/report.md` |

`python -m factory.run run` chains every stage. A stage is skipped when its output already exists, so a rerun is
free and keeps documented manual fixes. `--replay` serves every LLM answer from the cache.

## 3. Key design decisions

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:8da0bd4feb441887d3445bff6e805f40f479c7d445138cc1c2b2a30ac98af43e -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:253c1c9fad422695f4be4b91f73e06d9306f01e8c30b9b03a596c2dad48f8a16 -->

The LLM gateway serializes budget checks for calls sharing a cache. It estimates input usage and uses configured
rates, so provider billing after a lost response or changed prices can exceed the estimate.

<!-- /coderabbit-ai-generated:v1 -->

<!-- /coderabbit-ai-generated:v1 -->

| Decision | Why |
|---|---|
| **Blind tests.** The test agent never sees the solution, `context.md` or `facts.md` (its inputs' hashes are recorded in `tests_report.json`). | The tests can only check what the spec states, so a passing reference solution shows the spec is complete. Experiment T30: giving the agent the solution did **not** make stronger tests (mutation 0.844 non-blind vs 0.853 blind). |
| **Reader → writer spec flow** (two calls) | Writers that saw only the idea copied wrong facts, such as the exact error lines. Judged by results (T25): two-call specs led to 9/10 passing solutions, one-call specs to 7/9. Extra cost is about $0.0005 per spec. |
| **Context pack built with `ast`**, not an LLM summary | Summaries drop or invent details. Real source is exact and free. |
| **Real rendered `--help` output** for help-output features | Even with the layout code in the pack, models guessed section order and metavars wrong (T26). Real output fixed this (T27/T28). |
| **Deterministic repair prompts** (`llm.stable_text`, `PYTHONHASHSEED=0`) and a replay fallback for older repair calls | Tool output in repair prompts contained timings and temp paths, so replay missed every repair call. Fixed and verified: 9/10 solution patches replay byte-identical. |
| **Category-first selection.** k-means is sidelined (off by default since 2026-12-05; `FACTORY_KMEANS_BASELINE=1` turns the baseline back on). | On 10 click specs, k-means clusters were near-random (silhouette ≈ 0.015) and picked two tasks from the same category. Rules in order: valid, not excluded by a human, fewest manual fixes, highest mutation score, least similar. |
| **NMF topics as the unsupervised check**, not k-means (`diversity.topics`; comparison in `scripts/ml_compare.py` → `evidence/ml_compare.md`) | 5 methods × 2 text representations compared on the 10 specs. Silhouette ≤ 0.06 for all: 10 specs have no strong cluster structure, so no method should decide alone. NMF was stable across 20 seeds (1.0 vs k-means 0.81), and each topic is named by its top words (options / groups / help output / json / ranges). The selected five cover all 5 topics. |
| **Plain Python, no LangChain** | A fixed pipeline with a few retry loops. Fewer dependencies make judge runs more reliable, and everything goes through the cache and ledger. |
| **Versioned prompts** (`prompts/<name>_vN.md`). Old versions are never edited. | Editing a prompt changes every cache key. Keeping v1 keeps replay working. |

## 4. Variation strategy

Five behaviour categories, set by the ideator and checked by a person: `parsing`, `cross_param_rule`, `dispatch`,
`output_format`, `modify_existing`. The ideator proposes at least 2 ideas per category. The selector keeps one task
per category and reports the highest TF-IDF cosine similarity between the chosen specs. The leak check confirms
none of the features exists on click `main` (`evidence/leak_check.json`). One candidate was swapped out by a human
decision because it overlaps an existing click capability; the reason is in `evidence/selection_overrides.json`.

## 5. Quality evidence (free, local)

- **Oracle pre-check:** the reference patch is applied to a temp copy of click, and every blind test must pass.
- **nop pre-check:** every blind test must fail on unmodified click.
- **Flakiness:** 3 oracle runs and 3 nop runs per candidate, with PYTHONHASHSEED 0, 1 and 2; outcomes must be identical.
- **Mutation score:** our own small AST mutator, applied only to lines the patch adds. It flips comparisons, swaps
  and/or, drops `not`, flips booleans, shifts ints by 1, swaps +/- and deletes statements. Target ≥ 0.8, reject < 0.6.
- **Patch coverage:** a line tracer records which executable added lines the blind tests run.
- **Same pytest settings as Harbor:** every local check copies click's `pyproject.toml` (`filterwarnings = error`).
- **Independent solutions (T31b):** other models wrote patches from the spec alone; every patch they finished passes
  the blind tests (gpt-6.1-terra and gpt-6.2-sol: 61/61 on the selected five), so the tests check the spec, not our code.

### 5.1 Harbor validation (Docker, Harbor 0.25.0)

The 5 selected tasks are built into Harbor task folders by `scripts/build_harbor_tasks.py` (layout copied from
`harbor init --verifier-mode shared`). The verifier runs click's own suite plus the feature tests once, from click's
root. Reward follows the hackathon rule: any `pass_to_pass` failure gives 0.0, otherwise the share of passing
`fail_to_pass` tests.

- `pass_to_pass`: click's suite at `base_commit` inside the task image: 2434 passed, 24 skipped, 1 xfailed
  (stress tests excluded). The first image lacked the `less` pager and 24 pager tests failed; `less` was added to the
  Dockerfile so every existing test passes at the base commit, as the rules require.
- Results, all 5 valid: nop 0.0 (no feature test passes, no regression), oracle 1.0 (all feature tests pass, no
  regression), and two repeat oracle runs per task also 1.0. 20 runs in total (`evidence/harbor_matrix.md`).
- `harbor lint` gives one warning: the verifier shares the agent's sandbox (`environment_mode = "shared"`). This is
  deliberate: the tests must run on the agent's changed copy of click.

## 6. Observability and logs

Every run leaves a trace on disk that explains what happened, how long it took and what it cost. No log ever
holds an API key.

| Log | Written by | One row per | Fields |
|---|---|---|---|
| `evidence/run_log.jsonl` | `factory/pipeline.py` `RunLog` | pipeline step of a `run` | `ts`, `run_id`, `event` (run_start, stage, quality, local_results, select, run_end), task, stage/script, status (kept / made / FAILED / error), `seconds`, `usd` added |
| `cache/ledger.jsonl` | `factory/llm.py` | paid LLM call | `ts`, stage, model, cache key, tokens in/out/cached, `usd`, truncated, `latency_s`, `retries` |
| `cache/<key>.json` | `factory/llm.py` | LLM answer | full system prompt, prompt, reply, usage: the audit trail (e.g. proof of what the blind test agent saw) |
| `cache/truncated/<key>.txt` | `factory/llm.py` | reply cut at max_tokens | partial reply, never served from cache |
| `candidates/<id>/spec_lint.json`, `solution/solution_report.json`, `tests/tests_report.json` | each stage | candidate | attempts, problems found on every attempt, prompt version, model, nop check, input hashes |
| `evidence/<id>/local_result.json` | `pipeline.local_results` | candidate | every local check combined, plus Harbor result when present |
| `docs/manual_fixes.md` | by hand | hand edit to generated output | file, what changed, why |

Console: each stage prints one-line progress; provider retries (`[llm] ... retry`), backup-model switches and
replay repair matches go to stderr. `run` ends with a table per candidate, the run time, the dollars this run spent
and cache stats (hits, misses, fallbacks, retries).

`evidence/report.md` section 7 summarises the last run from `run_log.jsonl`: seconds and dollars per step, and a
warning when a run never reached `run_end` (crashed or stopped). This is how the 26-minute run was explained: a
per-mutant timeout of 120 s; after lowering it to 20 s a full replay run takes about 5.5 minutes.

Useful queries:

```bash
# slowest steps of the last run
python -c "from factory import pipeline; [print(e['seconds'], e['event'], e.get('task') or e.get('script','')) for e in sorted(pipeline.last_run('.'), key=lambda e: -e.get('seconds', 0))[:5]]"
# spend by stage / model
python -c "from factory import llm; import json; print(json.dumps(llm.spend_report(), indent=1))"
```

## 7. Assumptions

- The target is click 8.5.1 at the pinned commit. The judges' Docker image clones that commit.
- Click's stress tests (about 31,000) are excluded from every suite run (`-m "not stress"`), including Harbor's
  `pass_to_pass`. They take about 45 minutes per run; locally they pass with and without all five patches (30,000).
- Harbor 0.25.x file conventions are copied from `harbor init -t <name> --verifier-mode shared` (Harbor 0.25.0),
  never guessed.

## 8. Reused components

- pallets/click (target repository, BSD-3-Clause), pytest, Harbor 0.25.x (validation).
- scikit-learn (TF-IDF, k-means, PCA), numpy, matplotlib (cluster plot), pydantic (stage contracts in
  `factory/schemas.py`), click (our CLI), python-dotenv, and the `openai` client library (OpenAI, and Perplexity's
  OpenAI-compatible API).

## 9. Models

See `docs/models_used.md`. Main: `openai/gpt-6-luna` for reader, spec, solution and tests. Backup:
`google/gemini-3.8-flash`. Ideation used `perplexity/deepseek-v4.1-flash`. Every model can be overridden per stage
with `FACTORY_MODEL_<STAGE>`.

### 9.1 Cost

| What | Amount | Source |
| --- | --- | --- |
| Total API spend, all providers | about **$5** | OpenAI and Perplexity billing pages (includes development testing, failed and retried calls, and experiments made outside the pipeline's spend record) |
| Pipeline LLM calls | **$1.02** | `cache/ledger.jsonl`, summed in `evidence/report.md` (every call made through `factory/llm.py`) |
| Re-running the pipeline | **$0** | `--replay` answers every call from `cache/` |

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:d0375fc5e4039b3649746c55bca2df1caec172c10f146099be77fb0828507dcd -->

The budget check in `.env.example` (`FACTORY_BUDGET_USD=8.0`) serializes calls sharing a cache. It estimates input usage and uses configured rates, so it cannot guarantee provider billing for changed prices or responses lost after a request is billed.

<!-- /coderabbit-ai-generated:v1 -->

## 10. Known limits

- Hand edits were needed on 5 candidates (listed in `docs/manual_fixes.md`). Replay reproduces the pre-edit output.
- The mutation tool is ours, not mutmut, and survivors may be equivalent mutants. The selected five's survivors were
  reviewed by hand (`evidence/mutation_survivors.md`): 3 small spec rules have no blind test.
- An automatic repair loop driven by Harbor results is designed but not built.
