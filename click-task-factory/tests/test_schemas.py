"""Contract tests for factory.schemas, including the golden fixture files."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from factory import schemas
from factory.schemas import Feature, Provenance, QualityResult, RunResult

GOLDEN = Path(__file__).resolve().parent.parent / "fixtures" / "golden-duration"
HASH = "a" * 40


def _feature(**kw):
    base = dict(task_id="click-duration-type", title="Duration type", category="parsing",
                summary="Add click.Duration that parses 1h30m into a timedelta.", files_touched=["src/click/types.py"])
    base.update(kw)
    return Feature(**base)


def test_feature_ok():
    assert _feature().prompt_version == "v1"


@pytest.mark.parametrize("bad", ["Click-Upper", "ab", "-leading", "has space", "x" * 70])
def test_feature_bad_task_id(bad):
    with pytest.raises(ValidationError):
        _feature(task_id=bad)


def test_feature_bad_category():
    with pytest.raises(ValidationError):
        _feature(category="networking")


def test_feature_rejects_unknown_field():
    with pytest.raises(ValidationError):
        _feature(surprise=1)


def _run(**kw):
    base = dict(task_id="click-duration-type", base_commit=HASH, nop_reward=0.0, oracle_reward=1.0,
                flake_runs=[1.0, 1.0])
    base.update(kw)
    return RunResult(**base)


def test_run_result_valid():
    assert _run().valid


@pytest.mark.parametrize("kw", [
    {"nop_reward": 0.2}, {"oracle_reward": 0.9}, {"nop_reward": None}, {"oracle_reward": None},
    {"flake_runs": [1.0, 0.5]}, {"flake_runs": []}, {"flake_runs": [None]},
])
def test_run_result_invalid(kw):
    assert not _run(**kw).valid


def test_base_commit_must_be_40_hex():
    with pytest.raises(ValidationError):
        _run(base_commit="abc123")


def test_quality_score_range():
    with pytest.raises(ValidationError):
        QualityResult(task_id="click-duration-type", category="parsing", mutation_score=1.5)


def test_save_and_load_roundtrip(tmp_path):
    f = _feature()
    p = schemas.save(f, tmp_path / "x" / "feature.json")
    assert schemas.load(Feature, p) == f


def test_golden_fixtures_validate():
    schemas.load(Feature, GOLDEN / "feature.json")
    schemas.load(RunResult, GOLDEN / "run_result.json")
    schemas.load(QualityResult, GOLDEN / "quality_result.json")


def test_provenance_requires_models():
    with pytest.raises(ValidationError):
        Provenance(task_id="click-duration-type", base_commit=HASH, category="parsing", prompt_version="v1")
