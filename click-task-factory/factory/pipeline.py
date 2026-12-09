"""Helpers for the one-command pipeline (`python -m factory.run run`): local quality checks, per-candidate
local results, and the final category-first selection. No LLM calls here (all free).

Validity rule (project rule): only Docker/Harbor nop = 0.0 and oracle = 1.0 decides. Until the
evidence/<id>/run_result.json exists, a candidate is "locally valid" if the free local checks pass; the report
always says which source was used.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MUTATION_REJECT = 0.6   # plan: reject below 0.6, target >= 0.8


class RunLog:
    """Structured run log: one JSON line per event in evidence/run_log.jsonl (append-only, never holds secrets).

    Every `run` gets a run_id; each step records status, wall seconds and the dollars it added to the ledger, so a
    slow or costly run can be explained afterwards (added 2026-12-04 after a 26-minute run left no trace)."""

    def __init__(self, root: Path, **args) -> None:
        import datetime as dt
        import time

        self._time = time
        self.path = Path(root) / "evidence" / "run_log.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self.t0 = time.monotonic()
        self.event("run_start", args=args)

    def event(self, kind: str, **fields) -> None:
        import datetime as dt

        row = {"ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "run_id": self.run_id,
               "event": kind, **fields}
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    def step(self, kind: str, **fields):
        """Context manager: `with log.step("stage", task=..., stage=...) as rec: rec["status"] = ...`."""
        from contextlib import contextmanager

        from factory import llm

        @contextmanager
        def _cm():
            rec: dict = {"status": "ok"}
            t, usd = self._time.monotonic(), llm.spent_usd()
            try:
                yield rec
            except BaseException as e:
                rec["status"] = f"error: {type(e).__name__}"
                raise
            finally:
                self.event(kind, **fields, **rec, seconds=round(self._time.monotonic() - t, 2),
                           usd=round(llm.spent_usd() - usd, 6))
        return _cm()

    def end(self, **fields) -> float:
        secs = round(self._time.monotonic() - self.t0, 1)
        self.event("run_end", seconds=secs, **fields)
        return secs


def last_run(root: Path) -> list[dict]:
    """Events of the most recent run in evidence/run_log.jsonl (empty if none)."""
    path = Path(root) / "evidence" / "run_log.jsonl"
    if not path.is_file():
        return []
    rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not rows:
        return []
    rid = rows[-1]["run_id"]
    return [r for r in rows if r["run_id"] == rid]


def candidate_ids(candidates_dir: Path) -> list[str]:
    return sorted(p.name for p in Path(candidates_dir).iterdir() if (p / "feature.json").is_file())


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def run_quality_scripts(root: Path, ids: list[str], *, repo: Path | None = None, echo=print, log: RunLog | None = None) -> None:
    """Free local checks: oracle pre-check, flakiness (3+3 runs), mutation + patch coverage."""
    import contextlib

    for script in ("oracle_precheck.py", "flake_check.py", "mutation_check.py"):
        echo(f"[quality] {script} ({len(ids)} candidates)")
        ctx = log.step("quality", script=script, candidates=len(ids)) if log else contextlib.nullcontext({})
        with ctx as rec:
            r = subprocess.run([sys.executable, str(root / "scripts" / script), "--repo", str(Path(repo or root / "click").resolve()), str(root), *ids],
                               cwd=root, capture_output=True, text=True, timeout=3600)
            rec["exit_code"] = r.returncode
            if r.returncode != 0:
                rec["status"] = "failed"
                rec["error_tail"] = (r.stderr or r.stdout)[-400:]
                echo(f"[quality] {script} FAILED: {(r.stderr or r.stdout)[-400:]}")
                raise RuntimeError(f"quality check failed: {script}")


def manual_fix_counts(root: Path) -> dict[str, int]:
    """Rows per task in docs/manual_fixes.md (the hand edits to generated output)."""
    counts: dict[str, int] = {}
    path = root / "docs" / "manual_fixes.md"
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\|\s*\d{4}-\d{2}-\d{2}\s*\|\s*([a-z0-9-]+)\s*\|", line)
            if m:
                counts[m.group(1)] = counts.get(m.group(1), 0) + 1
    return counts


def harbor_result(root: Path, tid: str, candidates_dir: Path | None = None, evidence_dir: Path | None = None) -> dict | None:
    """The Harbor evidence/<id>/run_result.json, checked with the RunResult contract, or None."""
    path = (evidence_dir or root / "evidence") / tid / "run_result.json"
    if not path.is_file():
        return None
    from factory.schemas import RunResult
    try:
        rr = RunResult.model_validate_json(path.read_text(encoding="utf-8"))
    except Exception as e:  # a bad file is reported, never treated as valid
        return {"error": f"invalid run_result.json: {e}"[:300], "valid": False}
    from factory.config import BASE_COMMIT
    from factory.evidence import artifact_hashes
    actual = artifact_hashes((candidates_dir or root / "candidates") / tid)
    matched = bool(actual and rr.artifact_hashes == actual and rr.task_id == tid and rr.base_commit == BASE_COMMIT)
    return {**rr.model_dump(), "valid": rr.valid and matched,
            "error": "Harbor evidence is missing or mismatches current artifacts/base commit" if not matched else None}


def local_results(root: Path, ids: list[str], candidates_dir: Path | None = None, repo: Path | None = None) -> dict[str, dict]:
    """Combine every free check into evidence/<id>/local_result.json and return them."""
    cands = Path(candidates_dir) if candidates_dir else root / "candidates"
    ev = root / "evidence"
    oracle = _load(root / "oracle_precheck.json")
    flake = _load(ev / "flake_local.json")
    mut = _load(ev / "mutation_local.json")
    leak = _load(ev / "leak_check.json").get("candidates", {})
    fixes = manual_fix_counts(root)
    from factory.evidence import quality_inputs
    out = {}
    for tid in ids:
        cand = cands / tid
        feat = _load(cand / "feature.json")
        f2p = _load(cand / "tests" / "fail_to_pass.json") if (cand / "tests" / "fail_to_pass.json").is_file() else []
        o, fl, m = oracle.get(tid, {}), flake.get(tid, {}), mut.get(tid, {})
        inputs = quality_inputs(cand, Path(repo or root / "click"))
        fresh = bool(inputs and all(record.get("_inputs") == inputs for record in (o, fl, m)))
        # Do not display or use metrics from different validation inputs.
        o = o if inputs and o.get("_inputs") == inputs else {}
        fl = fl if inputs and fl.get("_inputs") == inputs else {}
        m = m if inputs and m.get("_inputs") == inputs else {}
        res = {
            "task_id": tid,
            "category": feat.get("category", ""),
            "has_spec": (cand / "instruction.md").is_file(),
            "has_solution": (cand / "solution" / "solution.patch").is_file(),
            "has_tests": (cand / "tests" / "test_feature.py").is_file(),
            "fail_to_pass": len(f2p) if isinstance(f2p, list) else 0,
            "local_oracle_ok": o.get("status") == "OK",
            "local_oracle": o.get("f2p_passing", ""),
            "local_nop_ok": bool(fl) and fl.get("nop", {}).get("passed_each_run", [1])[0] == 0,
            "flake_stable": fl.get("stable"),
            "mutation_score": m.get("mutation", {}).get("score"),
            "patch_coverage": m.get("patch_coverage", {}).get("ratio"),
            "leak": leak.get(tid, {}).get("verdict", "not checked"),
            "manual_fixes": fixes.get(tid, 0),
            "harbor": harbor_result(root, tid, cands),
        }
        ms = res["mutation_score"]
        res["locally_valid"] = bool(fresh and res["has_spec"] and res["has_solution"] and res["has_tests"] and res["local_oracle_ok"]
                                    and res["local_nop_ok"] and res["flake_stable"]
                                    and ms is not None and ms >= MUTATION_REJECT and res["leak"] != "RED")
        h = res["harbor"]
        res["valid"] = h["valid"] if h else res["locally_valid"]
        res["valid_source"] = "harbor" if h else "local checks; not run in Harbor"
        (ev / tid).mkdir(parents=True, exist_ok=True)
        (ev / tid / "local_result.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8", newline="\n")
        out[tid] = res
    return out


def select(root: Path, results: dict[str, dict], k: int = 5, candidates_dir: Path | None = None) -> dict:
    """Category-first selection (one task per category) with explicit tie-break rules, plus the k-means
    baseline for comparison. Human decisions come from evidence/selection_overrides.json."""
    from factory import diversity

    cands = Path(candidates_dir) if candidates_dir else root / "candidates"
    overrides = _load(root / "evidence" / "selection_overrides.json").get("exclude", {})
    texts = {t: (cands / t / "instruction.md").read_text(encoding="utf-8")
             for t, r in results.items() if r["valid"]}
    pool = [diversity.Candidate(t, texts[t], results[t]["category"], results[t]["mutation_score"] or 0.0, True)
            for t in sorted(texts)]
    chosen = diversity.select_by_category(pool, k=k, exclude=set(overrides),
                                          fixes={t: results[t]["manual_fixes"] for t in texts})
    # k-means is sidelined (2026-12-05, user decision): it never decided the selection, its clusters are weak on
    # these specs (silhouette ~0.03) and NMF topics are the readable check. Opt in with FACTORY_KMEANS_BASELINE=1.
    baseline = {"skipped": "k-means baseline off by default; set FACTORY_KMEANS_BASELINE=1 to run it"}
    if os.environ.get("FACTORY_KMEANS_BASELINE", "").strip() == "1":
        try:
            km = diversity.select_diverse(pool, k=k)
            baseline = {"selected": km.selected, "silhouette": km.silhouette,
                        "max_pairwise_similarity": km.max_pairwise_similarity}
            diversity.plot(pool, km, root / "evidence" / "clusters.png")
        except Exception as e:  # a baseline/plot problem must never stop the run (report only)
            baseline = {"error": f"{type(e).__name__}: {e}"}
    try:
        tp = diversity.topics(pool, k=k)
        covered = sorted({tp["assignment"][s] for s in chosen.selected})
        topic_check = {**tp, "selected_topics": {s: tp["assignment"][s] for s in chosen.selected},
                       "topics_covered": len(covered), "of": k}
    except Exception as e:  # report only, never stops the run
        topic_check = {"error": f"{type(e).__name__}: {e}"}
    sel = {
        "rule": ["valid (Harbor if present, else local checks)", "not excluded by a human decision",
                 "fewest manual fixes", "highest mutation score", "least similar to the others"],
        "selected": chosen.selected,
        "categories": {t: results[t]["category"] for t in chosen.selected},
        "max_pairwise_similarity": chosen.max_pairwise_similarity,
        "excluded_by_human": overrides,
        "topic_check": topic_check,
        "kmeans_baseline": baseline,
        "valid_source": sorted({results[t]["valid_source"] for t in chosen.selected}),
    }
    (root / "evidence" / "selection.json").write_text(json.dumps(sel, indent=2) + "\n", encoding="utf-8", newline="\n")
    return sel
