"""Regression tests for the repository review findings."""
import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

from factory import sandbox
from scripts.mutation_check import mutation_sites, mutate


def test_comparison_mutations_change_each_operator():
    tree = ast.parse("value = 1 < x < 3")
    sites = [site for site in mutation_sites(tree, {1}) if site[0].startswith("cmp:")]
    assert [ast.unparse(mutate(tree, *site[:2])) for site in sites] == [
        "value = 1 >= x < 3", "value = 1 < x >= 3"]


def test_sandbox_fails_closed_if_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox.shutil, "which", lambda name: None)
    with pytest.raises(sandbox.SandboxUnavailable):
        sandbox.run([sys.executable, "-c", "pass"], cwd=tmp_path, env={}, timeout=5)


def test_sandbox_hides_host_files_environment_and_network(tmp_path, monkeypatch):
    work = tmp_path / "work"
    work.mkdir()
    secret = tmp_path / "secret"
    secret.write_text("synthetic")
    monkeypatch.setenv("REVIEW_SYNTHETIC_SECRET", "synthetic")
    code = f'''import os, pathlib, socket
assert "REVIEW_SYNTHETIC_SECRET" not in os.environ
assert not pathlib.Path({str(secret)!r}).exists()
s = socket.socket()
s.settimeout(1)
try:
    s.connect(("1.1.1.1", 53))
except OSError:
    pass
else:
    raise AssertionError("network access was available")
'''
    result = sandbox.run([sys.executable, "-c", code], cwd=work, env=dict(os.environ), timeout=10)
    assert result.returncode == 0, result.stderr


def test_harbor_wrapper_records_inputs_and_rejects_changed_package(tmp_path, monkeypatch):
    import json
    from scripts import build_harbor_tasks, run_harbor_validation
    source = tmp_path / "candidates" / "click-example"
    for name, value in {"feature.json": '{"title":"Example", "category":"other"}',
                        "instruction.md": "spec", "solution/solution.patch": "patch",
                        "tests/test_feature.py": "test", "tests/fail_to_pass.json": '[]'}.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)
    task = build_harbor_tasks.build("click-example", tmp_path / "tasks", [], tmp_path / "candidates")
    out = tmp_path / "jobs"
    def fake_run(command):
        job = out / "job-one"
        job.mkdir()
        (job / "result.json").write_text(json.dumps({"n_total_trials": 1, "stats": {"n_errored_trials": 0}}))
        trial = job / "trial"
        trial.mkdir()
        (trial / "result.json").write_text(json.dumps({"task_name": "click-task-factory/click-example",
            "config": {"agent": {"name": "nop"}}, "exception_info": None,
            "verifier_result": {"rewards": {"reward": 0.0}}}))
        return subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr(run_harbor_validation.subprocess, "run", fake_run)
    monkeypatch.setattr(sys, "argv", ["run_harbor_validation", "--task", str(task), "--agent", "nop", "--out", str(out)])
    run_harbor_validation.main()
    proof = json.loads((out / "job-one" / "factory_validation.json").read_text())
    assert proof["task_id"] == "click-example" and proof["agent"] == "nop"
    assert proof["artifact_hashes"]["instruction.md"]
    (task / "tests" / "grade.py").write_text("changed")
    with pytest.raises(SystemExit, match="do not match"):
        run_harbor_validation.main()


def test_harbor_wrapper_rejects_errored_trial_even_when_process_exits_zero(tmp_path, monkeypatch):
    import json
    from scripts import build_harbor_tasks, run_harbor_validation
    source = tmp_path / "candidates" / "click-example"
    for name, value in {"feature.json": '{"title":"Example", "category":"other"}',
                        "instruction.md": "spec", "solution/solution.patch": "patch",
                        "tests/test_feature.py": "test", "tests/fail_to_pass.json": '[]'}.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)
    task = build_harbor_tasks.build("click-example", tmp_path / "tasks", [], tmp_path / "candidates")
    out = tmp_path / "jobs"
    def fake_run(command):
        job = out / "job-one"
        job.mkdir()
        (job / "result.json").write_text(json.dumps({"n_total_trials": 1, "stats": {"n_errored_trials": 1}}))
        (job / "trial").mkdir()
        (job / "trial" / "result.json").write_text("{}")
        return subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr(run_harbor_validation.subprocess, "run", fake_run)
    monkeypatch.setattr(sys, "argv", ["runner", "--task", str(task), "--agent", "nop", "--out", str(out)])
    with pytest.raises(SystemExit, match="did not complete"):
        run_harbor_validation.main()
    assert not (out / "job-one" / "factory_validation.json").exists()


def test_record_harbor_results_requires_matching_proof_and_reward(tmp_path, monkeypatch):
    import json
    from scripts import record_harbor_results
    matrix = tmp_path / "matrix.tsv"
    rows = []
    for i, (agent, reward) in enumerate((("nop", 0.0), ("oracle", 1.0), ("oracle", 1.0))):
        job = tmp_path / f"job{i}"
        job.mkdir()
        (job / "factory_validation.json").write_text(json.dumps({"task_id": "click-example", "agent": agent,
                                                                 "reward": reward, "artifact_hashes": {"x": "hash"}, "package_hashes": {"y": "hash"}}))
        rows.append(f"click-example\t{agent}\t{reward}\t0/1\t0\tjob{i}")
    matrix.write_text("\n".join(rows) + "\n")
    monkeypatch.setattr(record_harbor_results, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["record", str(matrix)])
    record_harbor_results.main()
    result = json.loads((tmp_path / "evidence/click-example/run_result.json").read_text())
    assert result["artifact_hashes"] == {"x": "hash"} and result["flake_runs"] == [1.0]
    matrix.write_text("\n".join(rows).replace("oracle\t1.0", "oracle\t0.5", 1) + "\n")
    with pytest.raises(SystemExit, match="invalid validation inputs"):
        record_harbor_results.main()
    matrix.write_text("\n".join(rows) + "\n")
    proof_path = tmp_path / "job2" / "factory_validation.json"
    proof = json.loads(proof_path.read_text())
    proof["package_hashes"] = {"y": "different"}
    proof_path.write_text(json.dumps(proof))
    with pytest.raises(SystemExit, match="inconsistent validation inputs"):
        record_harbor_results.main()
