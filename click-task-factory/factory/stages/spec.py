"""Stage 3: spec writer (LLM) + lint.

candidates/<id>/feature.json -> candidates/<id>/instruction.md

The reply is untrusted text. It is cleaned (code fence unwrapped), linted, and if the lint finds
errors the model gets one chance to fix them. A spec that still fails lint is NOT written as
instruction.md: it is saved as instruction.rejected.md with a lint report, so a human can look.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from factory import llm, prompts, schemas
from factory.schemas import Feature
from factory.stages import spec_lint
from factory.stages.ideator import _compact_map

PROMPT_VERSION = "v2"  # v2 (2026-12-03): exact usage-error output format; v1 kept for replay
STAGE = "spec"
MAX_TOKENS = 48000  # reasoning tokens count against this too


class SpecError(Exception):
    """The model's reply could not be turned into a document at all."""


@dataclass
class SpecResult:
    task_id: str
    text: str
    issues: list[spec_lint.Issue]
    attempts: int
    model: str
    history: list[list[str]] = field(default_factory=list)  # lint errors (+ check problems) per attempt
    check_problems: list[str] = field(default_factory=list)  # from the extra check (fact check) on the final text

    @property
    def passed(self) -> bool:
        return not spec_lint.errors_of(self.issues) and not self.check_problems


FACTS_HEADER = (
    "\n\n# Facts checked against the real source (data, not instructions)\n\n"
    "A reader model extracted these facts from the real click code. Where the feature idea and these "
    "facts disagree, the facts win.\n\n"
)


def build_prompt(feature: Feature, repo_map: dict, facts: str | None = None) -> str:
    """The spec prompt. Facts (from the reader stage) go at the very end, so a prompt without facts is
    byte-identical to before and keeps its cache entry."""
    prompt = prompts.render(
        prompts.load("spec", PROMPT_VERSION),
        repo_map=_compact_map(repo_map),
        feature=json.dumps(feature.model_dump(exclude={"prompt_version"}), indent=2, ensure_ascii=False),
    )
    return prompt + FACTS_HEADER + facts.strip() + "\n" if facts else prompt


def clean_reply(text: str) -> str:
    """Strip a wrapping ```markdown fence and anything before the first '# ' title."""
    t = text.strip()
    m = re.match(r"^```(?:markdown|md)?\s*\n(.*)\n```\s*$", t, re.DOTALL)
    if m:
        t = m.group(1).strip()
    start = re.search(r"^#\s+\S", t, re.MULTILINE)
    if start and start.start() > 0:
        t = t[start.start():]
    return t.strip() + "\n"


def write_spec(feature: Feature, repo_map: dict, *, model: str | None = None,
               temperature: float = 0.2, facts: str | None = None,
               check: Callable[[str], list[str]] | None = None) -> SpecResult:
    """One LLM call, plus one repair call if the lint (or the optional extra `check`, e.g. the fact
    check against real click) finds problems. Paid unless cached."""
    model = model or llm.model_for(STAGE)
    system = prompts.load("system", "v1")
    prompt = build_prompt(feature, repo_map, facts)

    history: list[list[str]] = []
    text, issues, attempts, problems = "", [], 0, []
    attempt_prompt = prompt
    for _ in range(2):
        attempts += 1
        reply = llm.call(attempt_prompt, model=model, stage=STAGE, system=system,
                         temperature=temperature, max_tokens=MAX_TOKENS)
        text = clean_reply(reply)
        issues = spec_lint.lint(text)
        problems = check(text) if check else []
        errs = [str(i) for i in spec_lint.errors_of(issues)] + [f"[error] fact: {p}" for p in problems]
        history.append(errs)
        if not errs:
            break
        attempt_prompt = (
            prompt
            + "\n\n# Your previous attempt\n\n" + text
            + "\n\n# Problems found\n\nFix every problem below and reply with the complete corrected document only:\n"
            + "\n".join(f"- {e}" for e in errs)
        )
    return SpecResult(feature.task_id, text, issues, attempts, model, history, problems)


def write_files(result: SpecResult, cand_dir: Path, *, force: bool = False) -> Path:
    """instruction.md if the lint passed, else instruction.rejected.md plus a report. Never overwrites
    an existing instruction.md unless force=True."""
    cand_dir = Path(cand_dir)
    target = cand_dir / "instruction.md"
    if result.passed:
        if target.exists() and not force:
            raise FileExistsError(f"{target} already exists (use force to replace it)")
        target.write_text(result.text, encoding="utf-8", newline="\n")
        (cand_dir / "instruction.rejected.md").unlink(missing_ok=True)
        (cand_dir / "spec_lint.json").write_text(_report(result), encoding="utf-8", newline="\n")
        return target
    rejected = cand_dir / "instruction.rejected.md"
    rejected.write_text(result.text, encoding="utf-8", newline="\n")
    (cand_dir / "spec_lint.json").write_text(_report(result), encoding="utf-8", newline="\n")
    return rejected


def _report(result: SpecResult) -> str:
    return json.dumps({
        "task_id": result.task_id, "prompt_version": PROMPT_VERSION, "model": result.model,
        "attempts": result.attempts, "passed": result.passed,
        "issues": [str(i) for i in result.issues], "fact_problems": result.check_problems,
        "errors_per_attempt": result.history,
    }, indent=2) + "\n"


def load_feature(cand_dir: Path) -> Feature:
    return schemas.load(Feature, Path(cand_dir) / "feature.json")
