"""Mutation score + patch coverage of the blind tests (free, stdlib only, no LLM, no Docker).

For each candidate:
- Patch coverage: run the tests once against click + solution.patch with a line tracer; report how many of the
  executable lines ADDED by the patch the tests execute.
- Mutation score: make one small change at a time (AST) on code ADDED by the patch: flip comparison operators,
  swap and/or, drop `not`, flip True/False, shift int constants by one, swap +/-, replace a simple statement with
  `pass`. A mutant is KILLED if any test fails or errors. Score = killed / total. Survivors can be equivalent
  mutants (same behaviour), so a survivor needs a human look before it counts as a weak test.

Usage: python scripts/mutation_check.py <repo_root> [ids...]   -> writes evidence/mutation_local.json
Targets from the plan: mutation score >= 0.8 good, < 0.6 reject.
"""
import ast
import copy
import json
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from factory import sandbox
from factory.evidence import quality_inputs

MAX_MUTANTS = 60
TIMEOUTS = [0]   # mutants that hit TIMEOUT (counted as killed); reported per candidate
TIMEOUT = 20   # blind tests take ~1 s; an endless-loop mutant counts as killed after this

CMP_SWAP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.Gt: ast.LtE,
            ast.LtE: ast.Gt, ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In}

TRACER_CONFTEST = r'''
import json, os, sys, threading
_TARGETS = set(json.loads(os.environ["MUT_TRACE_FILES"]))
_HIT = {}
def _local(frame, event, arg):
    if event == "line":
        _HIT.setdefault(frame.f_code.co_filename, set()).add(frame.f_lineno)
    return _local
def _global(frame, event, arg):
    if os.path.normcase(os.path.abspath(frame.f_code.co_filename)) in _TARGETS:
        _HIT.setdefault(frame.f_code.co_filename, set()).add(frame.f_lineno)
        return _local
    return None
sys.settrace(_global); threading.settrace(_global)
def pytest_sessionfinish(session, exitstatus):
    sys.settrace(None)
    out = {os.path.normcase(os.path.abspath(k)): sorted(v) for k, v in _HIT.items()}
    with open(os.environ["MUT_TRACE_OUT"], "w", encoding="utf-8") as f:
        json.dump(out, f)
'''


def added_lines(patch_text: str) -> dict[str, set[int]]:
    """New-file line numbers of '+' lines, per file (paths like src/click/core.py)."""
    out: dict[str, set[int]] = {}
    cur, new_no = None, 0
    for line in patch_text.splitlines():
        if line.startswith("+++ "):
            cur = line[4:].strip()
            cur = cur[2:] if cur.startswith("b/") else cur
            out.setdefault(cur, set())
        elif line.startswith("@@"):
            new_no = int(re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", line).group(1))
        elif cur and not line.startswith("---"):
            if line.startswith("+"):
                out[cur].add(new_no)
                new_no += 1
            elif line.startswith("-"):
                pass
            else:
                new_no += 1
    return out


def _is_docstring(node: ast.AST) -> bool:
    return isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)


def executable_added(tree: ast.Module, added: set[int]) -> set[int]:
    lines = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.stmt) and not _is_docstring(node) and node.lineno in added:
            lines.add(node.lineno)
    return lines


def mutation_sites(tree: ast.Module, added: set[int]) -> list[tuple[str, int, str]]:
    """(kind, index-in-walk-order, description) for every mutable node on an added line."""
    sites = []
    for i, node in enumerate(ast.walk(tree)):
        ln = getattr(node, "lineno", None)
        if ln not in added:
            continue
        if isinstance(node, ast.Compare):
            for j, op in enumerate(node.ops):
                if type(op) in CMP_SWAP:
                    sites.append((f"cmp:{j}", i, f"line {ln}: {type(op).__name__} -> {CMP_SWAP[type(op)].__name__} (#{j})"))
        elif isinstance(node, ast.BoolOp):
            sites.append(("boolop", i, f"line {ln}: {type(node.op).__name__} -> {'Or' if isinstance(node.op, ast.And) else 'And'}"))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            sites.append(("not", i, f"line {ln}: drop `not`"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            sites.append(("bool", i, f"line {ln}: {node.value} -> {not node.value}"))
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            sites.append(("int", i, f"line {ln}: {node.value} -> {node.value + 1}"))
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
            sites.append(("binop", i, f"line {ln}: {type(node.op).__name__} swapped"))
        elif (isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Expr, ast.Return, ast.Raise))
              and not _is_docstring(node)):
            sites.append(("del", i, f"line {ln}: statement -> pass/None"))
    return sites


def mutate(tree: ast.Module, kind: str, index: int) -> ast.Module:
    t = copy.deepcopy(tree)
    nodes = list(ast.walk(t))
    node = nodes[index]
    if kind.startswith("cmp:"):
        j = int(kind.split(":", 1)[1])
        node.ops[j] = CMP_SWAP[type(node.ops[j])]()
    elif kind == "boolop":
        node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
    elif kind == "not":
        parent = next(p for p in nodes if any(c is node for c in ast.iter_child_nodes(p)))
        for field, val in ast.iter_fields(parent):
            if val is node:
                setattr(parent, field, node.operand)
            elif isinstance(val, list):
                for k, v in enumerate(val):
                    if v is node:
                        val[k] = node.operand
    elif kind == "bool":
        node.value = not node.value
    elif kind == "int":
        node.value = node.value + 1
    elif kind == "binop":
        node.op = ast.Sub() if isinstance(node.op, ast.Add) else ast.Add()
    elif kind == "del":
        repl = ast.Return(value=ast.Constant(None)) if isinstance(node, ast.Return) else ast.Pass()
        for p in nodes:
            for field, val in ast.iter_fields(p):
                if isinstance(val, list):
                    for k, v in enumerate(val):
                        if v is node:
                            val[k] = ast.copy_location(repl, node)
    return ast.fix_missing_locations(t)


def run_pytest(src_dir: Path, test_dir: Path, extra_env: dict | None = None) -> bool:
    """True if all tests pass."""
    env = dict(os.environ, PYTHONPATH=str(src_dir), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", **(extra_env or {}))
    try:
        r = sandbox.run([sys.executable, "-m", "pytest", "-q", "-x", "-o", "addopts=", "-p", "no:cacheprovider",
                         "--rootdir", str(test_dir), "tests/test_feature.py"],
                        cwd=test_dir, workspace=test_dir.parent, env=env, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        TIMEOUTS[0] += 1
        return False
    return r.returncode == 0


def check(root: Path, tid: str, repo: Path | None = None) -> dict:
    repo = Path(repo or root / "click")
    cand = root / "candidates" / tid
    patch = cand / "solution" / "solution.patch"
    with tempfile.TemporaryDirectory(prefix="mut-") as td:
        td = Path(td)
        shutil.copytree(repo / "src", td / "src")
        subprocess.run(["git", "apply", str(patch)], cwd=td, check=True, capture_output=True)
        tdir = td / "t"
        (tdir / "tests").mkdir(parents=True)
        shutil.copy(cand / "tests" / "test_feature.py", tdir / "tests" / "test_feature.py")
        shutil.copy(repo / "pyproject.toml", tdir / "pyproject.toml")  # click's pytest settings

        added = added_lines(patch.read_text(encoding="utf-8"))
        files = {rel: td / rel for rel in added if rel.endswith(".py")}
        trees = {rel: ast.parse(p.read_text(encoding="utf-8")) for rel, p in files.items()}

        # patch coverage
        (tdir / "conftest.py").write_text(TRACER_CONFTEST, encoding="utf-8")
        targets = [os.path.normcase(os.path.abspath(p)) for p in files.values()]
        trace_out = td / "trace.json"
        baseline_ok = run_pytest(td / "src", tdir, {"MUT_TRACE_FILES": json.dumps(targets),
                                                    "MUT_TRACE_OUT": str(trace_out)})
        (tdir / "conftest.py").unlink()
        hits = json.loads(trace_out.read_text(encoding="utf-8")) if trace_out.is_file() else {}
        exe_total, exe_hit, missed = 0, 0, []
        for rel, p in files.items():
            exe = executable_added(trees[rel], added[rel])
            got = set(hits.get(os.path.normcase(os.path.abspath(p)), []))
            exe_total += len(exe)
            exe_hit += len(exe & got)
            missed += [f"{rel}:{n}" for n in sorted(exe - got)]

        # mutation score
        mutants = []
        for rel in files:
            mutants += [(rel, *s) for s in mutation_sites(trees[rel], added[rel])]
        mutants = mutants[:MAX_MUTANTS]
        killed, survived, invalid = 0, [], 0
        for rel, kind, idx, desc in mutants:
            original = files[rel].read_text(encoding="utf-8")
            try:
                code = ast.unparse(mutate(trees[rel], kind, idx))
                compile(code, str(files[rel]), "exec")
            except Exception:
                invalid += 1
                continue
            files[rel].write_text(code, encoding="utf-8")
            try:
                ok = run_pytest(td / "src", tdir)
            finally:
                files[rel].write_text(original, encoding="utf-8")
            if ok:
                survived.append(f"{rel} {desc}")
            else:
                killed += 1
        total = killed + len(survived)
    return {"baseline_tests_pass": baseline_ok,
            "patch_coverage": {"executable_added_lines": exe_total, "executed": exe_hit,
                               "ratio": round(exe_hit / exe_total, 3) if exe_total else None, "not_executed": missed},
            "mutation": {"mutants": total, "killed": killed, "survived": survived, "invalid_skipped": invalid,
                         "score": round(killed / total, 3) if total else None}}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args()
    root = args.root.resolve()
    repo = (args.repo or root / "click").resolve()
    ids = args.ids or sorted(p.name for p in (root / "candidates").iterdir() if p.is_dir())
    out_path = root / "evidence" / "mutation_local.json"
    out_path.parent.mkdir(exist_ok=True)
    report = json.loads(out_path.read_text(encoding="utf-8")) if out_path.is_file() else {}
    for tid in ids:
        t0, TIMEOUTS[0] = time.monotonic(), 0
        r = check(root, tid, repo)
        r["_inputs"] = quality_inputs(root / "candidates" / tid, repo)
        r["seconds"], r["timeouts"] = round(time.monotonic() - t0, 1), TIMEOUTS[0]
        report[tid] = r
        m, c = r["mutation"], r["patch_coverage"]
        print(f"{tid:34} mutation {m['killed']}/{m['mutants']} = {m['score']}   "
              f"coverage {c['executed']}/{c['executable_added_lines']} = {c['ratio']}   baseline ok: {r['baseline_tests_pass']}   {r['seconds']}s, {r['timeouts']} timeouts",
              flush=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
