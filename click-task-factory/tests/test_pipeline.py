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
