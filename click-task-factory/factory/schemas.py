"""Handoff contracts between pipeline stages.

Every file passed from one stage to another is validated against one of these models.
Do not change a model without telling the other owners first.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

Category = Literal["parsing", "cross_param_rule", "dispatch", "output_format", "modify_existing", "other"]

TASK_ID_PATTERN = r"^[a-z0-9][a-z0-9-]{2,60}$"
COMMIT_PATTERN = r"^[0-9a-f]{40}$"


class _Contract(BaseModel):
    """Strict base: unknown fields are an error, so a typo never passes silently."""

    model_config = ConfigDict(extra="forbid")


class Feature(_Contract):
    """One candidate feature. Written by the ideator to candidates/<id>/feature.json."""

    task_id: str = Field(pattern=TASK_ID_PATTERN)
    title: str = Field(min_length=3)
    category: Category
    summary: str = Field(min_length=10)
    files_touched: list[str] = Field(default_factory=list)
    prompt_version: str = "v1"


class RunResult(_Contract):
    """Harbor validation result. Written by the validator to evidence/<id>/run_result.json."""

    task_id: str = Field(pattern=TASK_ID_PATTERN)
    base_commit: str = Field(pattern=COMMIT_PATTERN)
    nop_reward: float | None = None          # None = environment crashed
    oracle_reward: float | None = None
    flake_runs: list[float | None] = Field(default_factory=list)  # extra oracle runs
    repair_attempts: int = Field(default=0, ge=0)
    harbor_version: str = ""
    logs_dir: str = ""
    artifact_hashes: dict[str, str] | None = None  # absent in historical results

    @property
    def valid(self) -> bool:
        """nop == 0.0, oracle == 1.0, and every extra oracle run gives the same reward."""
        return (
            self.nop_reward == 0.0
            and self.oracle_reward == 1.0
            and len(self.flake_runs) > 0
            and all(r == self.oracle_reward for r in self.flake_runs)
        )


class QualityResult(_Contract):
    """Quality-gate result. Written to evidence/<id>/quality_result.json."""

    task_id: str = Field(pattern=TASK_ID_PATTERN)
    category: Category
    mutation_score: float | None = Field(default=None, ge=0.0, le=1.0)
    patch_coverage: float | None = Field(default=None, ge=0.0, le=1.0)
    leak_found: bool = False
    max_similarity_to_others: float | None = Field(default=None, ge=0.0, le=1.0)
    rejection_reasons: list[str] = Field(default_factory=list)


class Provenance(_Contract):
    """Per-task metadata assembled by the packager. Written to evidence/<id>/task_metadata.json."""

    task_id: str = Field(pattern=TASK_ID_PATTERN)
    base_commit: str = Field(pattern=COMMIT_PATTERN)
    category: Category
    solution_model: str
    test_model: str
    prompt_version: str
    repair_attempts: int = Field(default=0, ge=0)
    nop_reward: float | None = None
    oracle_reward: float | None = None
    mutation_score: float | None = Field(default=None, ge=0.0, le=1.0)


M = TypeVar("M", bound=BaseModel)


def load(model: type[M], path: str | Path) -> M:
    """Read a JSON file and validate it against `model`. Raises pydantic.ValidationError on mismatch."""
    return model.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))


def save(obj: BaseModel, path: str | Path) -> Path:
    """Write a validated model as pretty JSON (UTF-8, LF), creating parent folders."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(obj.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
    return p
