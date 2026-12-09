"""Run one Harbor validation and capture the task artifacts actually submitted.

Use once per nop/oracle run; point record_harbor_results.py at the resulting job directories.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from factory.config import BASE_COMMIT
from factory.evidence import artifact_hashes, package_hashes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", type=Path, required=True)
    parser.add_argument("--agent", choices=("nop", "oracle"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    task = args.task.resolve()
    out = args.out.resolve()
    hashes = artifact_hashes(task)
    manifest = json.loads((task / "artifact_manifest.json").read_text(encoding="utf-8"))
    package = package_hashes(task)
    metadata = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
    if metadata.get("metadata", {}).get("base_commit") != BASE_COMMIT:
        raise SystemExit("task base commit does not match the pinned target")
    if not hashes or not package or manifest != {"artifact_hashes": hashes, "package_hashes": package}:
        raise SystemExit("task artifacts do not match the build manifest; rebuild the task")
    out.mkdir(parents=True, exist_ok=True)
    before = {p.name for p in out.iterdir()}
    result = subprocess.run(["harbor", "run", "-p", str(task), "-a", args.agent, "-k", "1", "-o", str(out),
                             "--no-delete", "-y"])
    if result.returncode:
        raise SystemExit(result.returncode)
    if (artifact_hashes(task) != hashes or package_hashes(task) != package
            or json.loads((task / "artifact_manifest.json").read_text()) != manifest):
        raise SystemExit("task artifacts changed during Harbor run; evidence was not recorded")
    jobs = [p for p in out.iterdir() if p.is_dir() and p.name not in before and (p / "result.json").is_file()]
    if len(jobs) != 1:
        raise SystemExit("could not identify exactly one Harbor job; evidence was not recorded")
    job = jobs[0]
    result = json.loads((job / "result.json").read_text(encoding="utf-8"))
    trials = list(job.glob("*/result.json"))
    if (result.get("n_total_trials") != 1 or result.get("stats", {}).get("n_errored_trials") != 0
            or len(trials) != 1):
        raise SystemExit("Harbor trial did not complete successfully; evidence was not recorded")
    trial = json.loads(trials[0].read_text(encoding="utf-8"))
    reward = (trial.get("verifier_result") or {}).get("rewards", {}).get("reward")
    if (trial.get("exception_info") is not None or trial.get("task_name") != f"click-task-factory/{task.name}"
            or trial.get("config", {}).get("agent", {}).get("name") != args.agent
            or not isinstance(reward, (float, int)) or isinstance(reward, bool) or not 0 <= reward <= 1):
        raise SystemExit("Harbor trial has no valid verifier reward; evidence was not recorded")
    proof = {"task_id": task.name, "agent": args.agent, "artifact_hashes": hashes,
             "package_hashes": package, "reward": reward}
    (jobs[0] / "factory_validation.json").write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    print(f"recorded validation inputs in {jobs[0]}")


if __name__ == "__main__":
    main()
