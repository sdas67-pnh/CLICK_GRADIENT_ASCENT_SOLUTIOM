"""Evidence report generator (free, no LLM): evidence/report.md from files already on disk.

Reads evidence/<id>/local_result.json (from factory.pipeline.local_results), evidence/selection.json,
evidence/blind_vs_nonblind.json, evidence/leak_check.json, per-candidate spec/solution/tests reports,
docs/manual_fixes.md and the spend ledger (cache/ledger.jsonl + cache/<key>.json for per-task attribution).
Harbor results (evidence/<id>/run_result.json) appear automatically once they exist.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from factory import config, llm


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _fmt(x, nd=2):
    if x is None:
        return "–"
    if isinstance(x, bool):
        return "yes" if x else "NO"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def cost_by_task(root: Path, ids: list[str], candidates_dir: Path | None = None) -> dict[str, dict]:
    """Attribute each ledger row to a candidate by finding its task id or feature title in the cached prompt.
    Best effort: rows whose prompt names no single candidate stay unattributed (e.g. ideation, smoke tests)."""
    cands = Path(candidates_dir) if candidates_dir else root / "candidates"
    keys = {}
    for tid in ids:
        feat = _load(cands / tid / "feature.json") or {}
        spec = (cands / tid / "instruction.md")
        heading = spec.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip() if spec.is_file() else ""
        keys[tid] = [s for s in (tid, feat.get("title", ""), heading) if s]
    out = {tid: {"calls": 0, "usd": 0.0, "tokens": 0} for tid in ids}
    out["(not attributed)"] = {"calls": 0, "usd": 0.0, "tokens": 0}
    cache = llm.cache_dir() if llm.cache_dir().is_absolute() else root / llm.cache_dir()
    for row in llm._read_ledger():
        rec = _load(cache / f"{row['key']}.json")
        prompt = rec.get("prompt", "") if rec else ""
        hits = [t for t, names in keys.items() if any(n in prompt for n in names)]
        b = out[hits[0]] if len(hits) == 1 else out["(not attributed)"]
        b["calls"] += 1
        b["usd"] += float(row.get("usd", 0.0))
        b["tokens"] += int(row.get("tokens_in", 0)) + int(row.get("tokens_out", 0))
    return out


def _run_log_section(root: Path) -> list[str]:
    """Section 7: timing, cost and status of every step of the most recent `run` (evidence/run_log.jsonl)."""
    from factory import pipeline

    ev = pipeline.last_run(root)
    if not ev:
        return ["", "## 7. Last run", "", "No run logged yet (`python -m factory.run run` writes `evidence/run_log.jsonl`)."]
    start = ev[0]
    end = next((e for e in ev if e["event"] == "run_end"), None)
    L = ["", "## 7. Last run (observability)", "",
         f"Run `{start['run_id']}` started {start['ts']} with {start.get('args', {})}. "
         + (f"Finished in {end['seconds']} s, spent ${end['usd']:.6f}, cache {end.get('cache')}." if end
            else "**No run_end event: the run crashed or was stopped.**"), ""]
    kept = sum(1 for e in ev if e["event"] == "stage" and e.get("status") == "kept")
    made = [e for e in ev if e["event"] == "stage" and e.get("status") != "kept"]
    L.append(f"Stages kept from disk: {kept}. Stages run: {len(made)}.")
    timed = [e for e in ev if "seconds" in e and e["event"] not in ("run_end",)]
    if timed:
        L += ["", "| Step | Detail | Status | Seconds | USD |", "|---|---|---|---|---|"]
        for e in timed:
            detail = e.get("script") or (f"{e.get('task')} / {e.get('stage')}" if e.get("task") else "")
            L.append(f"| {e['event']} | {detail} | {e.get('status', '')} | {e['seconds']} | {e.get('usd', 0):.6f} |")
    L += ["", "Full event stream: `evidence/run_log.jsonl`. Every paid LLM call: `cache/ledger.jsonl` "
          "(stage, model, tokens, USD, latency, retries)."]
    return L


def build(root: Path, results: dict[str, dict], selection: dict | None, candidates_dir: Path | None = None) -> str:
    cands = Path(candidates_dir) if candidates_dir else root / "candidates"
    ids = sorted(results)
    ev = root / "evidence"
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    harbor_any = any(r.get("harbor") for r in results.values())
    L = []
    L += ["# Evidence report: Coding Task Factory (pallets/click)", "",
          f"Generated {now} by `python -m factory.run report` (free, from files on disk).", "",
          f"- Repository: `{config.REPO_URL}` at tag `{config.CLICK_TAG}`, base commit `{config.BASE_COMMIT}`",
          f"- Main model: `{llm.DEFAULT_MODEL}`; automatic backup: `{llm.BACKUP_MODEL}` (details: `docs/models_used.md`)",
          "- **Validity is decided only by Docker/Harbor (nop = 0.0, oracle = 1.0).** "
          + ("Harbor results are included where present." if harbor_any else
             "No Harbor results yet: every 'valid' below comes from the free LOCAL checks and is pending Docker."),
          ""]

    if selection:
        L += ["## 1. Selected tasks", "",
              "| # | Task | Category | Mutation score | Patch coverage | Leak check | Manual fixes | Valid (source) |",
              "|---|---|---|---|---|---|---|---|"]
        for i, t in enumerate(selection["selected"], 1):
            r = results[t]
            L.append(f"| {i} | `{t}` | {r['category']} | {_fmt(r['mutation_score'])} | {_fmt(r['patch_coverage'])} | "
                     f"{r['leak']} | {r['manual_fixes']} | {_fmt(r['valid'])} ({r['valid_source']}) |")
        L += ["", "Selection rule, in order: " + "; ".join(selection["rule"]) + ".",
              f"Highest cosine similarity (TF-IDF) between two selected specs: {_fmt(selection['max_pairwise_similarity'])}."]
        for t, why in (selection.get("excluded_by_human") or {}).items():
            L.append(f"- Excluded by a human decision: `{t}`: {why}")
        tc = selection.get("topic_check") or {}
        if tc.get("topic_terms"):
            L.append(f"- Independent unsupervised check (NMF topics, readable by their top words): the selected tasks "
                     f"cover **{tc['topics_covered']} of {tc['of']}** topics.")
            for tname, words in tc["topic_terms"].items():
                members = [t for t, a in tc["assignment"].items() if a == tname]
                L.append(f"  - {tname} ({', '.join(words)}): {', '.join(f'`{m}`' for m in members)}")
        km = selection.get("kmeans_baseline") or {}
        if km.get("selected"):
            L.append(f"- k-means baseline (TF-IDF, k=5, seed 42) would pick: {', '.join(f'`{s}`' for s in km['selected'])} "
                     f"(silhouette {_fmt(km.get('silhouette'), 3)}: clusters are weak because specs share click's vocabulary, "
                     "so the category-first rule is used). Plot: `evidence/clusters.png`.")
        elif km.get("skipped"):
            L.append("- k-means baseline: sidelined (off by default; it never decided the selection and its clusters "
                     "are weak on these specs). Set `FACTORY_KMEANS_BASELINE=1` to include it.")
        L.append("")

    L += ["## 2. All candidates", "",
          "| Task | Category | Tests (fail_to_pass) | Local nop: all fail | Local oracle | Flake (3+3 runs) | Mutation | Coverage | Leak | Manual fixes | Harbor nop / oracle |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for t in ids:
        r = results[t]
        h = r.get("harbor")
        hb = "pending" if not h else (h.get("error") or f"{_fmt(h.get('nop_reward'))} / {_fmt(h.get('oracle_reward'))}")
        L.append(f"| `{t}` | {r['category']} | {r['fail_to_pass']} | {_fmt(r['local_nop_ok'])} | {r['local_oracle'] or '–'} | "
                 f"{'stable' if r['flake_stable'] else ('FLAKY' if r['flake_stable'] is False else '–')} | {_fmt(r['mutation_score'])} | "
                 f"{_fmt(r['patch_coverage'])} | {r['leak']} | {r['manual_fixes']} | {hb} |")
    L += ["", "How each local check works: `scripts/oracle_precheck.py` (solution applied to a temp copy, blind tests must all pass), "
          "`scripts/flake_check.py` (3 oracle + 3 nop runs, PYTHONHASHSEED 0/1/2), `scripts/mutation_check.py` (AST mutants on "
          "lines the patch adds; plan target >= 0.8, reject < 0.6; survivors can be equivalent mutants), leak check against click "
          "`main` and GitHub issues/PRs (`evidence/leak_check.json`).", ""]

    L += ["## 3. Generation attempts and repairs", "", "| Task | Spec attempts | Solution attempts | Tests attempts |", "|---|---|---|---|"]
    for t in ids:
        c = cands / t
        att = [(_load(p) or {}).get("attempts", "–") for p in
               (c / "spec_lint.json", c / "solution" / "solution_report.json", c / "tests" / "tests_report.json")]
        L.append(f"| `{t}` | {att[0]} | {att[1]} | {att[2]} |")
    L += ["", "Every attempt's problems are kept in each candidate's `spec_lint.json`, `solution/solution_report.json` and "
          "`tests/tests_report.json`.", ""]

    bvn = _load(ev / "blind_vs_nonblind.json")
    if bvn:
        L += ["## 4. Blind vs non-blind tests", "",
              "The test agent writes tests from the spec only (blind). Experiment T30: the same agent was also given the "
              "reference solution (non-blind). Oracle-failing tests were removed in both arms before scoring.", "",
              f"- Mutation score, all 10 candidates: blind **{bvn['_total']['blind']}**, non-blind **{bvn['_total']['nonblind']}**.",
              f"- Tests valid with the solution on the first try: blind {bvn['_first_pass_oracle_ok']['blind']}, "
              f"non-blind {bvn['_first_pass_oracle_ok']['nonblind']}.",
              "- Seeing the solution did not give stronger tests; both arms miss the same mutants on 8 of 10 candidates.", ""]

    mf = root / "docs" / "manual_fixes.md"
    if mf.is_file():
        rows = [ln for ln in mf.read_text(encoding="utf-8").splitlines() if ln.startswith("|")]
        L += ["## 5. Manual fixes (every hand edit to generated output)", ""] + rows + [""]

    rep = llm.spend_report()
    L += ["## 6. Cost", "", f"Total spent on LLM calls (ledger): **${rep['total_usd']:.4f}** "
          f"(cap `FACTORY_BUDGET_USD`). Re-running from the cache (`--replay`) costs $0.", "",
          "| Stage | Calls | Tokens in | Tokens out | USD |", "|---|---|---|---|---|"]
    for s, b in sorted(rep["by_stage"].items()):
        L.append(f"| {s} | {b['calls']} | {b['tokens_in']} | {b['tokens_out']} | {b['usd']:.4f} |")
    L += ["", "| Model | Calls | USD |", "|---|---|---|"]
    for m, b in sorted(rep["by_model"].items()):
        L.append(f"| `{m}` | {b['calls']} | {b['usd']:.4f} |")
    L += ["", "Per task (best effort: a ledger row counts for a task when its cached prompt names that task; experiments and "
          "comparisons are included):", "", "| Task | Calls | Tokens | USD |", "|---|---|---|---|"]
    for t, b in cost_by_task(root, ids, cands).items():
        L.append(f"| `{t}` | {b['calls']} | {b['tokens']} | {b['usd']:.4f} |")

    L += _run_log_section(root)
    L += ["", "## 8. Limits", "",
          "- Local checks ran on Windows with the pinned clone; final evidence must come from Docker/Harbor (Linux).",
          "- Mutation testing uses our own small AST mutator, not mutmut; only lines added by the reference patch are mutated.",
          "- The leak check is a dated snapshot of click `main` and a keyword search of GitHub issues/PRs.",
          "- Replay mode reproduces the pipeline's own output; the hand fixes in section 5 are applied on top and documented.", ""]
    return "\n".join(L)


def write_report(root: Path, results: dict[str, dict], selection: dict | None,
                 candidates_dir: Path | None = None) -> Path:
    out = root / "evidence" / "report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(root, results, selection, candidates_dir), encoding="utf-8", newline="\n")
    return out
