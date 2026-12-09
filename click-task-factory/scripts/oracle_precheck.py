"""Local oracle pre-check: apply solution.patch to a temp copy of click/src, run the blind tests, compare with
fail_to_pass.json. Free; runs model-written code in a temp folder. Docker still decides validity."""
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

parser = argparse.ArgumentParser()
parser.add_argument("--repo", type=Path)
parser.add_argument("root", type=Path)
parser.add_argument("ids", nargs="*")
args = parser.parse_args()
ROOT = args.root.resolve()
REPO = (args.repo or ROOT / "click").resolve()
ids = args.ids or sorted(p.name for p in (ROOT / "candidates").iterdir() if p.is_dir())
OUT = ROOT / "oracle_precheck.json"
summary = json.loads(OUT.read_text(encoding="utf-8")) if OUT.is_file() else {}  # merge: a subset run keeps the rest
for tid in ids:
    cand = ROOT / "candidates" / tid
    patch, tests = cand / "solution" / "solution.patch", cand / "tests" / "test_feature.py"
    if not patch.is_file() or not tests.is_file():
        summary[tid] = {"status": "missing patch or tests"}
        continue
    f2p = json.loads((cand / "tests" / "fail_to_pass.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="oracle-") as td:
        td = Path(td)
        shutil.copytree(REPO / "src", td / "src")
        ap = subprocess.run(["git", "apply", str(patch)], cwd=td, capture_output=True, text=True)
        if ap.returncode:
            summary[tid] = {"status": "patch does not apply", "detail": ap.stderr[-500:]}
            continue
        (td / "tests").mkdir()
        shutil.copy(tests, td / "tests" / "test_feature.py")
        # click's own pytest settings (filterwarnings = error, markers), as when Harbor runs from click's root.
        # Without it a test that triggers a click warning passed here but fails there (found 2026-12-05).
        shutil.copy(REPO / "pyproject.toml", td / "pyproject.toml")
        env = dict(os.environ, PYTHONPATH=str(td / "src"), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        r = sandbox.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(td),
                         "--junitxml", str(td / "j.xml"), "tests/test_feature.py"], cwd=td, env=env, timeout=300)
        passed, failed = [], {}
        if (td / "j.xml").is_file():
            for tc in ET.parse(td / "j.xml").iter("testcase"):
                name = f"tests/test_feature.py::{tc.get('name')}"
                bad = tc.find("failure")
                bad = bad if bad is not None else tc.find("error")
                if bad is not None:
                    failed[name] = (bad.get("message") or "")[:300]
                elif tc.find("skipped") is None:
                    passed.append(name)
        ok = [i for i in f2p if i in passed]
        summary[tid] = {"status": "OK" if len(ok) == len(f2p) and f2p else "FAIL",
                        "f2p_passing": f"{len(ok)}/{len(f2p)}", "failed": failed,
                        "tail": "" if failed or f2p else r.stdout[-400:]}
for tid in ids:
    summary[tid]["_inputs"] = quality_inputs(ROOT / "candidates" / tid, REPO)
for tid, s in summary.items():
    print(f"{tid:34} {s['status']:6} {s.get('f2p_passing', '')}")
    for n, m in s.get("failed", {}).items():
        print(f"    FAIL {n.split('::')[1]}: {m}")
OUT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
