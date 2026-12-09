import json

import pytest

from factory import pipeline


def test_runlog_records_steps_and_errors(tmp_path):
    log = pipeline.RunLog(tmp_path, replay=True)
    log.event("stage", task="t1", stage="spec", status="kept")
    with log.step("quality", script="x.py") as rec:
        rec["exit_code"] = 0
    with pytest.raises(RuntimeError):
        with log.step("stage", task="t1", stage="tests"):
            raise RuntimeError("boom")
    log.end(usd=0.0)
    ev = pipeline.last_run(tmp_path)
    kinds = [e["event"] for e in ev]
    assert kinds == ["run_start", "stage", "quality", "stage", "run_end"]
    assert ev[2]["exit_code"] == 0 and "seconds" in ev[2] and ev[2]["usd"] == 0
    assert ev[3]["status"] == "error: RuntimeError"
    assert all(e["run_id"] == log.run_id for e in ev)
    # one JSON object per line
    lines = (tmp_path / "evidence" / "run_log.jsonl").read_text(encoding="utf-8").splitlines()
    assert all(json.loads(ln) for ln in lines)


def test_last_run_only_returns_latest(tmp_path):
    p = tmp_path / "evidence" / "run_log.jsonl"
    p.parent.mkdir()
    p.write_text('{"run_id": "a", "event": "run_start"}\n{"run_id": "b", "event": "run_start"}\n', encoding="utf-8")
    assert [e["run_id"] for e in pipeline.last_run(tmp_path)] == ["b"]
    assert pipeline.last_run(tmp_path / "none") == []


def test_quality_check_propagates_error_and_forwards_repo(tmp_path, monkeypatch):
    from types import SimpleNamespace
    calls = []
    def run(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=1, stderr="failure", stdout="")
    monkeypatch.setattr(pipeline.subprocess, "run", run)
    with pytest.raises(RuntimeError, match="quality check failed"):
        pipeline.run_quality_scripts(tmp_path, ["click-example"], repo=tmp_path / "target", echo=lambda _: None)
    assert calls[0][calls[0].index("--repo") + 1] == str(tmp_path / "target")


def test_validation_evidence_must_match_current_candidate(tmp_path):
    from factory.config import BASE_COMMIT
    from factory.evidence import artifact_hashes, quality_inputs
    tid = "click-example"
    cand = tmp_path / "candidates" / tid
    for name, content in {"feature.json": '{"category":"parsing"}', "instruction.md": "spec",
                          "solution/solution.patch": "patch", "tests/test_feature.py": "test",
                          "tests/fail_to_pass.json": '["test"]'}.items():
        path = cand / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    repo = tmp_path / "click"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "code.py").write_text("pass")
    (repo / "pyproject.toml").write_text("")
    ev = tmp_path / "evidence" / tid
    ev.mkdir(parents=True)
    hashes = artifact_hashes(cand)
    rr = {"task_id": tid, "base_commit": BASE_COMMIT, "nop_reward": 0, "oracle_reward": 1,
          "flake_runs": [1], "artifact_hashes": hashes}
    (ev / "run_result.json").write_text(json.dumps(rr))
    assert pipeline.local_results(tmp_path, [tid])[tid]["valid"]
    (cand / "tests" / "test_feature.py").write_text("different")
    assert not pipeline.local_results(tmp_path, [tid])[tid]["valid"]
    rr.pop("artifact_hashes")
    (ev / "run_result.json").write_text(json.dumps(rr))
    assert not pipeline.local_results(tmp_path, [tid])[tid]["valid"]
    (ev / "run_result.json").unlink()
    inputs = quality_inputs(cand, repo)
    (tmp_path / "oracle_precheck.json").write_text(json.dumps({tid: {"status": "OK", "_inputs": inputs}}))
    (tmp_path / "evidence" / "flake_local.json").write_text(json.dumps({tid: {"stable": True, "nop": {"passed_each_run": [0]}, "_inputs": inputs}}))
    (tmp_path / "evidence" / "mutation_local.json").write_text(json.dumps({tid: {"mutation": {"score": 1}, "_inputs": inputs}}))
    assert pipeline.local_results(tmp_path, [tid])[tid]["valid"]
    (repo / "src" / "code.py").write_text("x = 1")
    assert not pipeline.local_results(tmp_path, [tid])[tid]["valid"]
