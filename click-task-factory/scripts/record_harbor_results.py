"""Turn a Harbor matrix (matrix.tsv from the nop/oracle runs) into evidence/<id>/run_result.json files.

matrix.tsv columns: task_id, agent (nop|oracle), reward, fail_to_pass passed/total, pass_to_pass failed, job dir.
Per task: the first nop row is nop_reward, the first oracle row is oracle_reward, later oracle rows are flake_runs.
Also writes evidence/harbor_matrix.md (a readable table of every run).

Usage:  python scripts/record_harbor_results.py <matrix.tsv> [--harbor-version 0.25.0]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


def _reward(s: str) -> float | None:
    return None if s in ("null", "", "-") else float(s)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("matrix", type=Path)
    ap.add_argument("--harbor-version", default="0.25.0")
    a = ap.parse_args()

    rows = [ln.split("\t") for ln in a.matrix.read_text(encoding="utf-8").splitlines() if ln.strip()]
    tasks: dict[str, dict] = {}
    for tid, agent, reward, f2p, p2p_failed, job in rows:
        job_path = Path(job)
        if not job_path.is_absolute():
            job_path = a.matrix.parent / job_path
        proof_path = job_path / "factory_validation.json"
        if not proof_path.is_file():
            raise SystemExit(f"missing validation inputs for {job}; rerun with run_harbor_validation.py")
        proof = json.loads(proof_path.read_text(encoding="utf-8"))
        if (proof.get("task_id") != tid or proof.get("agent") != agent or not proof.get("artifact_hashes")
                or not proof.get("package_hashes") or _reward(reward) != proof.get("reward")):
            raise SystemExit(f"invalid validation inputs for {job}")
        t = tasks.setdefault(tid, {"nop": None, "oracle": [], "jobs": [], "artifact_hashes": proof["artifact_hashes"],
                                   "package_hashes": proof["package_hashes"]})
        if proof["artifact_hashes"] != t["artifact_hashes"] or proof["package_hashes"] != t["package_hashes"]:
            raise SystemExit(f"inconsistent validation inputs for {tid}")
        t["jobs"].append(job)
        if agent == "nop" and t["nop"] is None:
            t["nop"] = _reward(reward)
        elif agent == "oracle":
            t["oracle"].append(_reward(reward))

    for tid, t in tasks.items():
        rr = {
            "task_id": tid,
            "base_commit": BASE_COMMIT,
            "nop_reward": t["nop"],
            "oracle_reward": t["oracle"][0] if t["oracle"] else None,
            "flake_runs": t["oracle"][1:],
            "repair_attempts": 0,
            "harbor_version": a.harbor_version,
            "logs_dir": ", ".join(t["jobs"]),
            "artifact_hashes": t["artifact_hashes"],
        }
        out = ROOT / "evidence" / tid / "run_result.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rr, indent=2) + "\n", encoding="utf-8")
        print("wrote", out.relative_to(ROOT), "nop", rr["nop_reward"], "oracle", rr["oracle_reward"], "repeats", rr["flake_runs"])

    md = ["# Harbor validation matrix", "",
          f"Harbor {a.harbor_version}, Docker, base commit `{BASE_COMMIT}`. Command per run:",
          "`harbor run -p tasks/<id> -a <nop|oracle> -k 1 -o harbor_out --no-delete -y`.", "",
          "Reward: any pass_to_pass test fails -> 0.0; else share of fail_to_pass tests passing.", "",
          "| Task | Agent | Reward | fail_to_pass passed | pass_to_pass failed | Harbor job |",
          "|---|---|---|---|---|---|"]
    for tid, agent, reward, f2p, p2p_failed, job in rows:
        md.append(f"| `{tid}` | {agent} | {reward} | {f2p} | {p2p_failed} | `{job}` |")
    (ROOT / "evidence" / "harbor_matrix.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote evidence/harbor_matrix.md")


if __name__ == "__main__":
    main()
