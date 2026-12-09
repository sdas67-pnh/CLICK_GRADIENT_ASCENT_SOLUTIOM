"""Local flakiness check (free, no LLM, no Docker).

For each candidate: run tests/test_feature.py 3 times against a temp copy of click with solution.patch applied
(oracle) and 3 times against the unpatched clone (nop), each run with a different PYTHONHASHSEED. A test is flaky
if its outcome differs between runs. Docker/Harbor flake runs remain the real evidence.

Usage: python scripts/flake_check.py <repo_root> [ids...]   -> writes evidence/flake_local.json
"""
import json
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from factory import sandbox
from factory.evidence import quality_inputs

RUNS = 3
PYPROJECT: Path | None = None  # click's pyproject.toml (pytest settings: filterwarnings = error), set in main()


def run_tests(src: Path, test_file: Path, seed: int) -> dict[str, str]:
    with tempfile.TemporaryDirectory(prefix="flake-") as td:
        td = Path(td)
        (td / "tests").mkdir()
        shutil.copy(test_file, td / "tests" / "test_feature.py")
        if PYPROJECT is not None:
            shutil.copy(PYPROJECT, td / "pyproject.toml")
        env = dict(os.environ, PYTHONPATH=str(src), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONHASHSEED=str(seed))
        sandbox.run([sys.executable, "-m", "pytest", "-q", "-o", "addopts=", "-p", "no:cacheprovider",
                     "--rootdir", str(td), "--junitxml", str(td / "j.xml"), "tests/test_feature.py"],
                    cwd=td, env=env, timeout=300, readonly=(src,))
        out = {}
        if (td / "j.xml").is_file():
            for tc in ET.parse(td / "j.xml").iter("testcase"):
                if tc.find("failure") is not None or tc.find("error") is not None:
                    out[tc.get("name")] = "fail"
                elif tc.find("skipped") is not None:
                    out[tc.get("name")] = "skip"
                else:
                    out[tc.get("name")] = "pass"
        return out


def main() -> None:
    global PYPROJECT
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args()
    root = args.root.resolve()
    repo = (args.repo or root / "click").resolve()
    PYPROJECT = repo / "pyproject.toml"
    ids = args.ids or sorted(p.name for p in (root / "candidates").iterdir() if p.is_dir())
    out = root / "evidence" / "flake_local.json"
    report = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}  # merge: a subset run keeps the rest
    for tid in ids:
        cand = root / "candidates" / tid
        tests, patch = cand / "tests" / "test_feature.py", cand / "solution" / "solution.patch"
        with tempfile.TemporaryDirectory(prefix="flake-src-") as td:
            td = Path(td)
            shutil.copytree(repo / "src", td / "src")
            subprocess.run(["git", "apply", str(patch)], cwd=td, check=True, capture_output=True)
            oracle = [run_tests(td / "src", tests, seed) for seed in range(RUNS)]
        nop = [run_tests(repo / "src", tests, seed) for seed in range(RUNS)]
        res = {}
        for mode, runs in (("oracle", oracle), ("nop", nop)):
            names = sorted(set().union(*runs))
            flaky = [n for n in names if len({r.get(n, "missing") for r in runs}) > 1]
            res[mode] = {"runs": RUNS, "tests": len(names), "flaky": flaky,
                         "passed_each_run": [sum(v == "pass" for v in r.values()) for r in runs]}
        res["stable"] = not res["oracle"]["flaky"] and not res["nop"]["flaky"]
        res["_inputs"] = quality_inputs(cand, repo)
        report[tid] = res
        print(f"{tid:34} {'STABLE' if res['stable'] else 'FLAKY '}  oracle passed per run {res['oracle']['passed_each_run']}"
              f"  nop passed per run {res['nop']['passed_each_run']}")
        for mode in ("oracle", "nop"):
            for n in res[mode]["flaky"]:
                print(f"    flaky in {mode}: {n}")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
