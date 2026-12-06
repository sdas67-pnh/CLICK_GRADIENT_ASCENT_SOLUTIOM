"""Stage 4a: solution agent (LLM) + local check.

candidates/<id>/instruction.md (+ facts.md) -> candidates/<id>/solution/solution.patch

1. The model gets the spec, the facts sheet and the FULL current files the feature touches
   (cheap on the main model), and answers with SEARCH/REPLACE edit blocks.
2. The edits are applied to a throw-away copy of the pinned click clone (the clone itself is never
   changed). Only files under src/click/ may be edited.
3. Local check: the spec's own python examples are run against the patched copy, and optionally
   click's existing test suite (stress tests excluded). This RUNS MODEL-WRITTEN CODE locally, in a
   temp folder, with a timeout. It is a pre-check only: the Docker nop/oracle run decides validity.
4. On failure the model gets the errors and tries again (MAX_REPAIRS rounds), always against the
   original files.
"""

from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from factory import llm, prompts
from factory.schemas import Feature

PROMPT_VERSION = "v1"
STAGE = "solution"
MAX_TOKENS = 32000
MAX_REPAIRS = 2
EXAMPLE_TIMEOUT = 60
SUITE_TIMEOUT = 900
ALWAYS_FILES = ["src/click/__init__.py"]   # new public names are exported here

_BLOCK = re.compile(r"FILE:\s*(?P<path>\S+)\s*\n<{7} SEARCH\n(?P<search>.*?)\n?={7}\n(?P<replace>.*?)\n?>{7} REPLACE",
                    re.DOTALL)


class EditError(Exception):
    """An edit block could not be applied."""


@dataclass
class Edit:
    path: str
    search: str
    replace: str


@dataclass
class CheckResult:
    applied: bool = False
    apply_errors: list[str] = field(default_factory=list)
    examples_total: int = 0
    examples_failed: list[str] = field(default_factory=list)
    suite_ran: bool = False
    suite_ok: bool = False
    suite_summary: str = ""

    @property
    def ok(self) -> bool:
        return (self.applied and not self.examples_failed
                and (self.suite_ok or not self.suite_ran))

    def problems(self) -> list[str]:
        out = list(self.apply_errors)
        out += [f"spec example failed: {e}" for e in self.examples_failed]
        if self.suite_ran and not self.suite_ok:
            out.append(f"existing click tests failed: {self.suite_summary}")
        return out


@dataclass
class SolutionResult:
    task_id: str
    model: str
    attempts: int
    patch: str
    check: CheckResult
    history: list[list[str]] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.check.ok and bool(self.patch.strip())


# ----------------------------------------------------------------------------- prompt and parsing

def files_for(feature: Feature, repo: Path) -> dict[str, str]:
    paths = [p for p in feature.files_touched if p.startswith("src/click/") and p.endswith(".py")]
    for p in ALWAYS_FILES:
        if p not in paths:
            paths.append(p)
    return {p: (Path(repo) / p).read_text(encoding="utf-8") for p in paths if (Path(repo) / p).is_file()}


def build_prompt(spec_text: str, files: dict[str, str], facts: str | None) -> str:
    rendered = "\n\n".join(f"## {path}\n\n```python\n{text}\n```" for path, text in files.items())
    return prompts.render(prompts.load("solution", PROMPT_VERSION), files=rendered,
                          facts=(facts or "none").strip(), spec=spec_text.strip())


def parse_edits(reply: str) -> list[Edit]:
    return [Edit(m["path"].strip(), m["search"], m["replace"]) for m in _BLOCK.finditer(reply)]


def apply_edits(files: dict[str, str], edits: list[Edit]) -> dict[str, str]:
    """Apply edits in order to in-memory copies. Raises EditError naming the failing block."""
    out = dict(files)
    if not edits:
        raise EditError("no edit blocks found in the reply")
    for n, e in enumerate(edits, 1):
        if not e.path.startswith("src/click/") or ".." in e.path:
            raise EditError(f"block {n}: editing {e.path!r} is not allowed (only src/click/)")
        if e.path not in out:
            raise EditError(f"block {n}: {e.path!r} was not one of the files given")
        count = out[e.path].count(e.search) if e.search else 0
        if count != 1:
            what = "empty SEARCH" if not e.search else ("not found" if count == 0 else f"found {count} times")
            raise EditError(f"block {n} ({e.path}): SEARCH text {what}; it must match exactly once. "
                            f"First SEARCH line: {e.search.splitlines()[0][:100] if e.search else ''!r}")
        out[e.path] = out[e.path].replace(e.search, e.replace, 1)
    return out


def make_patch(before: dict[str, str], after: dict[str, str]) -> str:
    chunks = []
    for path in sorted(after):
        if after[path] == before.get(path):
            continue
        chunks.append("".join(difflib.unified_diff(
            before.get(path, "").splitlines(keepends=True), after[path].splitlines(keepends=True),
            fromfile=f"a/{path}", tofile=f"b/{path}")))
    return "".join(chunks)


# ----------------------------------------------------------------------------- local check

def _copy_clone(repo: Path, dest: Path) -> None:
    shutil.copytree(repo, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv", ".tox",
                                                              ".pytest_cache", "*.egg-info", "build", "dist"))


def example_blocks(spec_text: str) -> list[str]:
    examples = spec_text.split("## Examples", 1)[-1].split("\n## ", 1)[0] if "## Examples" in spec_text else ""
    return re.findall(r"```python\n(.*?)```", examples, re.DOTALL)


def local_check(repo: Path, patched: dict[str, str], spec_text: str, *, run_suite: bool) -> CheckResult:
    res = CheckResult(applied=True)
    with tempfile.TemporaryDirectory(prefix="factory-solution-") as tmp:
        ws = Path(tmp) / "click"
        _copy_clone(repo, ws)
        for path, text in patched.items():
            (ws / path).write_text(text, encoding="utf-8", newline="\n")
        # fixed hash seed: set/dict order in error output must not change between runs (replay keys)
        env = {**os.environ, "PYTHONPATH": str(ws / "src"), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
        blocks = example_blocks(spec_text)
        res.examples_total = len(blocks)
        for n, code in enumerate(blocks, 1):
            script = Path(tmp) / f"example_{n}.py"
            script.write_text(code, encoding="utf-8", newline="\n")
            try:
                r = subprocess.run([sys.executable, str(script)], cwd=tmp, env=env, capture_output=True,
                                   text=True, timeout=EXAMPLE_TIMEOUT)
                if r.returncode != 0:
                    res.examples_failed.append(f"example {n}: {(r.stderr or r.stdout).strip()[-700:]}")
            except subprocess.TimeoutExpired:
                res.examples_failed.append(f"example {n}: timed out after {EXAMPLE_TIMEOUT}s")
        if run_suite:
            res.suite_ran = True
            try:
                r = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "-x", "-p", "no:cacheprovider",
                                    "-m", "not stress"], cwd=ws, env=env, capture_output=True, text=True,
                                   timeout=SUITE_TIMEOUT)
                lines = [ln for ln in r.stdout.strip().splitlines() if ln.strip()]
                res.suite_ok = r.returncode == 0
                res.suite_summary = (lines[-1] if lines else r.stderr.strip()[-300:])
                if not res.suite_ok:
                    fails = [ln for ln in lines if ln.startswith(("FAILED", "ERROR", "E "))][:8]
                    res.suite_summary += (" | " + " | ".join(fails)) if fails else ""
            except subprocess.TimeoutExpired:
                res.suite_summary = f"timed out after {SUITE_TIMEOUT}s"
    return res


# ----------------------------------------------------------------------------- stage

def write_solution(feature: Feature, spec_text: str, repo: Path, *, facts: str | None = None,
                   model: str | None = None, run_suite: bool = True) -> SolutionResult:
    """Paid unless cached. Up to 1 + MAX_REPAIRS model calls."""
    model = model or llm.model_for(STAGE)
    system = prompts.load("system", "v1")
    files = files_for(feature, repo)
    prompt = build_prompt(spec_text, files, facts)

    history: list[list[str]] = []
    attempt_prompt, patch, check = prompt, "", CheckResult()
    for attempt in range(1, MAX_REPAIRS + 2):
        reply = llm.call(attempt_prompt, model=model, stage=STAGE, system=system, temperature=0.0,
                         max_tokens=MAX_TOKENS)
        edits = parse_edits(reply)
        try:
            patched = apply_edits(files, edits)
            patch = make_patch(files, patched)
            check = local_check(repo, patched, spec_text, run_suite=run_suite)
        except EditError as e:
            patch, check = "", CheckResult(apply_errors=[str(e)])
        problems = check.problems()
        history.append(problems)
        if check.ok and patch.strip():
            return SolutionResult(feature.task_id, model, attempt, patch, check, history)
        if attempt > MAX_REPAIRS:
            break
        attempt_prompt = (prompt + "\n\n# Your previous attempt\n\n" + reply.strip()
                          + "\n\n# Problems found\n\nFix every problem below. Reply with the complete set of edit blocks "
                            "again, applied to the ORIGINAL files shown above:\n"
                          + "\n".join(f"- {llm.stable_text(p)}" for p in problems))
    return SolutionResult(feature.task_id, model, len(history), patch, check, history)


def write_files(result: SolutionResult, cand_dir: Path, *, force: bool = False) -> Path:
    """solution/solution.patch if the local check passed, else solution/solution.rejected.patch.
    Always writes solution/solution_report.json. Never overwrites a passing patch without force."""
    out = Path(cand_dir) / "solution"
    out.mkdir(parents=True, exist_ok=True)
    target = out / ("solution.patch" if result.passed else "solution.rejected.patch")
    if result.passed and target.exists() and not force:
        raise FileExistsError(f"{target} already exists (use force to replace it)")
    target.write_text(result.patch, encoding="utf-8", newline="\n")
    if result.passed:
        (out / "solution.rejected.patch").unlink(missing_ok=True)
    report = {"task_id": result.task_id, "prompt_version": PROMPT_VERSION, "model": result.model,
              "attempts": result.attempts, "passed": result.passed, "check": asdict(result.check),
              "problems_per_attempt": result.history,
              "note": "local pre-check only; validity is decided by the Docker nop/oracle run"}
    (out / "solution_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    return target
