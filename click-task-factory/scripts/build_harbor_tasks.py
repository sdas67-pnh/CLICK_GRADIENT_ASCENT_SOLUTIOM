"""Build Harbor 0.25.x task folders from pipeline candidates (free, no LLM, standard library only).

Layout copied from `harbor init -t <name> --verifier-mode shared` (Harbor 0.25.0):
    <out>/<task_id>/
        instruction.md            the spec, the only file the agent sees
        task.toml                 Harbor metadata + repo, base_commit, license
        environment/Dockerfile    click cloned at base_commit, installed with pytest
        solution/solve.sh         oracle: git apply /solution/solution.patch
        solution/solution.patch
        tests/test.sh             verifier entry point (writes /logs/verifier/reward.txt)
        tests/grade.py            runs click's suite + feature tests once, computes the reward
        tests/outcome_plugin.py   pytest plugin that records each test's outcome
        tests/test_feature.py     hidden feature tests (copied to /app/tests/ at verify time)
        tests/fail_to_pass.json   feature test ids
        tests/pass_to_pass.json   click's own tests that pass at base_commit (regression)

Reward (hackathon rule): any pass_to_pass test fails -> 0.0; otherwise the share of fail_to_pass tests that pass.

Usage (inside Linux/WSL, so files keep LF endings):
    python3 scripts/build_harbor_tasks.py --out ~/hbwork/tasks --p2p pass_to_pass.json  id1 id2 ...
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from factory.evidence import artifact_hashes, package_hashes

ROOT = Path(__file__).resolve().parent.parent
REPO_URL = "https://github.com/pallets/click.git"
BASE_TAG = "8.5.1"
BASE_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
PYTEST = "pytest==8.4.1"

DOCKERFILE = f"""FROM python:3.12-slim

RUN apt-get update \\
    && apt-get install -y --no-install-recommends git less \\
    && rm -rf /var/lib/apt/lists/*

# pallets/click at the pinned base commit ({BASE_TAG}); all existing tests pass here.
RUN git clone {REPO_URL} /app \\
    && git -C /app checkout {BASE_COMMIT} \\
    && git -C /app config user.email "task@example.invalid" \\
    && git -C /app config user.name "task"

WORKDIR /app

RUN pip install --no-cache-dir -e . {PYTEST}

ENV PYTHONHASHSEED=0 \\
    PYTHONDONTWRITEBYTECODE=1
"""

SOLVE_SH = """#!/bin/bash
# Oracle: apply the reference patch at the click root.
set -euo pipefail
cd /app
git apply --whitespace=nowarn /solution/solution.patch
"""

TEST_SH = """#!/bin/bash
# Verifier: put the hidden feature tests in click's test folder, run click's suite once
# (stress tests excluded, click's own pytest settings apply), and write the reward.
cd /app
mkdir -p /logs/verifier
cp /tests/test_feature.py /app/tests/test_feature.py
python /tests/grade.py || echo 0 > /logs/verifier/reward.txt
"""

OUTCOME_PLUGIN = '''"""pytest plugin: record the outcome of every test (by node id) to $OUTCOME_FILE."""
import json
import os

_outcomes = {}


def pytest_runtest_logreport(report):
    nid = report.nodeid
    if report.when == "call":
        if hasattr(report, "wasxfail"):
            _outcomes[nid] = "xfailed" if report.skipped else "xpassed"
        else:
            _outcomes[nid] = report.outcome
    elif report.failed:  # setup/teardown error
        _outcomes[nid] = "error"
    elif report.skipped and nid not in _outcomes:
        _outcomes[nid] = "skipped"


def pytest_sessionfinish(session, exitstatus):
    with open(os.environ["OUTCOME_FILE"], "w") as f:
        json.dump(_outcomes, f, indent=0, sort_keys=True)
'''

GRADE_PY = '''"""Run the tests once and write the reward.

Reward: if any pass_to_pass test does not pass -> 0.0; else passed fail_to_pass / all fail_to_pass.
"""
import json
import os
import subprocess
import sys

OUT = "/logs/verifier"
outcome_file = os.path.join(OUT, "outcomes.json")
env = dict(os.environ, OUTCOME_FILE=outcome_file, PYTHONPATH="/tests")
cmd = [sys.executable, "-m", "pytest", "-m", "not stress", "-p", "outcome_plugin",
       "-p", "no:cacheprovider", "-q", "-rfE", "tests"]
with open(os.path.join(OUT, "pytest_output.txt"), "w") as log:
    subprocess.run(cmd, cwd="/app", env=env, stdout=log, stderr=subprocess.STDOUT)

outcomes = json.load(open(outcome_file)) if os.path.exists(outcome_file) else {}
f2p = json.load(open("/tests/fail_to_pass.json"))
p2p = json.load(open("/tests/pass_to_pass.json"))

p2p_failed = [t for t in p2p if outcomes.get(t) != "passed"]
f2p_passed = [t for t in f2p if outcomes.get(t) == "passed"]
f2p_failed = [t for t in f2p if outcomes.get(t) != "passed"]
reward = 0.0 if p2p_failed else (len(f2p_passed) / len(f2p) if f2p else 0.0)

with open(os.path.join(OUT, "reward.txt"), "w") as f:
    f.write(str(reward))
with open(os.path.join(OUT, "grading.json"), "w") as f:
    json.dump({"reward": reward,
               "fail_to_pass": {"total": len(f2p), "passed": len(f2p_passed), "failed": f2p_failed},
               "pass_to_pass": {"total": len(p2p), "failed": p2p_failed[:50], "failed_count": len(p2p_failed)}},
              f, indent=2)
print(f"reward={reward} f2p {len(f2p_passed)}/{len(f2p)} p2p_failed={len(p2p_failed)}/{len(p2p)}")
'''


def task_toml(task_id: str, feature: dict) -> str:
    title = feature.get("title", task_id).replace('"', "'")
    category = feature.get("category", "")
    return f'''schema_version = "1.4"
artifacts = []

[task]
name = "click-task-factory/{task_id}"
version = "1.0.0"
description = "{title}"
authors = []
keywords = ["click", "python", "feature", "{category}"]

[metadata]
repo_url = "{REPO_URL}"
repo_name = "pallets/click"
base_tag = "{BASE_TAG}"
base_commit = "{BASE_COMMIT}"
license = "BSD-3-Clause"
license_note = "pallets/click is BSD-3-Clause; task files generated by the Coding Task Factory pipeline"
language = "python"
test_runner = "pytest"
task_type = "feature"
category = "{category}"
difficulty = "medium"

[verifier]
timeout_sec = 1200.0
environment_mode = "shared"
collect = []

[verifier.env]

[agent]
timeout_sec = 1800.0

[environment]
network_mode = "public"
build_timeout_sec = 1200.0
os = "linux"
mcp_servers = []

[environment.env]

[solution.env]
'''


def lf(text: str) -> str:
    return text.replace("\r\n", "\n")


def write(path: Path, text: str, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(lf(text).encode("utf-8"))
    if executable:
        path.chmod(0o755)


def build(task_id: str, out: Path, p2p: list[str], candidates: Path) -> Path:
    src = candidates / task_id
    feature = json.loads((src / "feature.json").read_text(encoding="utf-8"))
    dst = out / task_id
    if dst.exists():
        shutil.rmtree(dst)
    write(dst / "instruction.md", (src / "instruction.md").read_text(encoding="utf-8"))
    write(dst / "task.toml", task_toml(task_id, feature))
    write(dst / "environment" / "Dockerfile", DOCKERFILE)
    write(dst / "solution" / "solve.sh", SOLVE_SH, executable=True)
    write(dst / "solution" / "solution.patch", (src / "solution" / "solution.patch").read_text(encoding="utf-8"))
    write(dst / "tests" / "test.sh", TEST_SH, executable=True)
    write(dst / "tests" / "grade.py", GRADE_PY)
    write(dst / "tests" / "outcome_plugin.py", OUTCOME_PLUGIN)
    write(dst / "tests" / "test_feature.py", (src / "tests" / "test_feature.py").read_text(encoding="utf-8"))
    f2p = json.loads((src / "tests" / "fail_to_pass.json").read_text(encoding="utf-8"))
    write(dst / "tests" / "fail_to_pass.json", json.dumps(f2p, indent=2) + "\n")
    write(dst / "tests" / "pass_to_pass.json", json.dumps(p2p, indent=0) + "\n")
    hashes = artifact_hashes(dst)
    package = package_hashes(dst)
    if hashes is None or package is None:
        raise ValueError("task package is missing validation artifacts")
    write(dst / "artifact_manifest.json", json.dumps({"artifact_hashes": hashes, "package_hashes": package}, indent=2) + "\n")
    return dst


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--p2p", type=Path, required=True, help="JSON list of click test ids passing at base_commit")
    ap.add_argument("--candidates", type=Path, default=ROOT / "candidates")
    a = ap.parse_args()
    p2p = json.loads(a.p2p.read_text())
    for tid in a.ids:
        print("built", build(tid, a.out, p2p, a.candidates))


if __name__ == "__main__":
    main()
