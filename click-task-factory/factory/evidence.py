"""Fingerprints for the inputs used by task validation."""
from __future__ import annotations

import hashlib
from pathlib import Path

PACKAGE_FILES = ("task.toml", "environment/Dockerfile", "solution/solve.sh", "tests/test.sh",
                 "tests/grade.py", "tests/outcome_plugin.py", "tests/pass_to_pass.json")
ARTIFACTS = ("instruction.md", "solution/solution.patch", "tests/test_feature.py", "tests/fail_to_pass.json")


def artifact_hashes(directory: Path) -> dict[str, str] | None:
    hashes = {}
    for name in ARTIFACTS:
        path = directory / name
        if not path.is_file():
            return None
        # Packaging normalizes text to LF.
        data = path.read_bytes().replace(b"\r\n", b"\n")
        hashes[name] = hashlib.sha256(data).hexdigest()
    return hashes


def package_hashes(directory: Path) -> dict[str, str] | None:
    result = {}
    for name in PACKAGE_FILES:
        path = directory / name
        if not path.is_file():
            return None
        result[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    # Docker build context and optional Compose overrides affect the executed task.
    for path in sorted((directory / "environment").rglob("*")):
        if path.is_file():
            result[path.relative_to(directory).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def quality_inputs(candidate: Path, repo: Path) -> dict | None:
    artifacts = artifact_hashes(candidate)
    src = repo / "src"
    config = repo / "pyproject.toml"
    if artifacts is None or not src.is_dir() or not config.is_file():
        return None
    digest = hashlib.sha256()
    for path in sorted(src.rglob("*.py")) + [config]:
        digest.update(path.relative_to(repo).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    tool_digest = hashlib.sha256()
    root = Path(__file__).resolve().parent.parent
    for rel in ("scripts/oracle_precheck.py", "scripts/flake_check.py", "scripts/mutation_check.py",
                "factory/sandbox.py", "factory/evidence.py"):
        tool_digest.update(rel.encode() + b"\0")
        tool_digest.update(hashlib.sha256((root / rel).read_bytes()).digest())
    return {"artifacts": artifacts, "repo_sha256": digest.hexdigest(), "checks_sha256": tool_digest.hexdigest()}
