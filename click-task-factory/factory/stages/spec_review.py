"""Stage 3b: independent spec review and arbitration (LLM, advisory).

Three calls per candidate, each with a different job:
  1. writer   (spec.write_spec)  reads repo map + feature.json  -> draft
  2. reviewer (this module)      reads ONLY the draft            -> list of problems
  3. arbiter  (this module)      reads draft + review + feature  -> final document, or REJECT

The free lint runs first; the reviewer runs only on a draft that passes lint, and the arbiter only
when the reviewer found something. Everything here is advisory: it shapes the spec. Whether a task
is VALID is decided only by Docker/Harbor (nop = 0.0, oracle = 1.0).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from factory import llm, prompts
from factory.schemas import Feature
from factory.stages import spec, spec_lint
from factory.stages.ideator import _compact_map, extract_json

PROMPT_VERSION = "v1"
REVIEW_STAGE = "spec_review"
ARBITER_STAGE = "spec_arbiter"
# A different model family from the writer would be ideal, but on 2026-12-02 DeepSeek V4 Pro spent all
# 48,000 output tokens thinking and returned an empty review ($0.19). Gemini answered reliably, so it is
# the default; override with FACTORY_MODEL_SPEC_REVIEW or --review-model.
REVIEW_DEFAULT_MODEL = "google/gemini-3.8-flash"
# Caps so a runaway reasoning model cannot burn the budget. A review is a short JSON list; the arbiter
# returns one full document (the Gemini writer needed about 7k output tokens for one).
REVIEW_MAX_TOKENS = 12000
ARBITER_MAX_TOKENS = 24000
ISSUE_KINDS = {"ambiguity", "missing_decision", "missing_message", "contradiction", "untestable", "leak"}


@dataclass
class ReviewedSpec:
    task_id: str
    draft: spec.SpecResult
    issues: list[dict] = field(default_factory=list)
    review_error: str = ""        # set when the review reply could not be used
    arbiter_used: bool = False
    arbiter_error: str = ""       # set when the arbiter's reply was cut off
    rejected_reason: str = ""     # the arbiter's REJECT reason, if any
    revision_failed_lint: list[str] = field(default_factory=list)
    final_text: str = ""
    models: dict = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return bool(self.final_text) and not self.rejected_reason

    @property
    def revised(self) -> bool:
        return self.passed and self.final_text != self.draft.text


def review_model(model: str | None = None) -> str:
    return model or os.environ.get("FACTORY_MODEL_SPEC_REVIEW", "").strip() or REVIEW_DEFAULT_MODEL


def build_review_prompt(spec_text: str) -> str:
    return prompts.render(prompts.load("spec_review", PROMPT_VERSION), spec=spec_text)


def build_arbiter_prompt(feature: Feature, repo_map: dict, spec_text: str, issues: list[dict]) -> str:
    return prompts.render(
        prompts.load("spec_arbiter", PROMPT_VERSION),
        repo_map=_compact_map(repo_map),
        feature=json.dumps(feature.model_dump(exclude={"prompt_version"}), indent=2, ensure_ascii=False),
        spec=spec_text,
        review=json.dumps({"issues": issues}, indent=2, ensure_ascii=False),
    )


def parse_review(text: str) -> list[dict]:
    """Issues from the reviewer's JSON. Unknown kinds are kept as 'other'; items without a problem are dropped."""
    data = extract_json(text)
    items = data.get("issues") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ValueError("expected a JSON object with an 'issues' list")
    out = []
    for it in items:
        if not isinstance(it, dict) or not str(it.get("problem", "")).strip():
            continue
        kind = str(it.get("kind", "other"))
        out.append({
            "kind": kind if kind in ISSUE_KINDS else "other",
            "where": str(it.get("where", "")),
            "problem": str(it["problem"]).strip(),
            "suggestion": str(it.get("suggestion", "")).strip(),
        })
    return out


def review(spec_text: str, *, model: str | None = None) -> list[dict]:
    """Reviewer call. The reviewer sees only the document (no repo map, no feature idea).
    One retry if the reply is not usable JSON; raises ValueError if both fail."""
    model = review_model(model)
    system = prompts.load("system", "v1")
    prompt = build_review_prompt(spec_text)
    attempt_prompt, last = prompt, ""
    for _ in range(2):
        reply = llm.call(attempt_prompt, model=model, stage=REVIEW_STAGE, system=system,
                         temperature=0.0, max_tokens=REVIEW_MAX_TOKENS)
        try:
            return parse_review(reply)
        except (ValueError, json.JSONDecodeError) as e:
            last = str(e)
            attempt_prompt = (prompt + "\n\n# Retry\n\nYour previous reply could not be used: "
                              + last + ". Reply with only the JSON object.")
    raise ValueError(f"review reply unusable twice: {last}")


def arbitrate(feature: Feature, repo_map: dict, spec_text: str, issues: list[dict], *,
              model: str | None = None) -> str:
    """Arbiter call. Returns the cleaned final document, or a string starting with 'REJECT:'."""
    model = model or llm.model_for(ARBITER_STAGE)
    reply = llm.call(build_arbiter_prompt(feature, repo_map, spec_text, issues), model=model, stage=ARBITER_STAGE,
                     system=prompts.load("system", "v1"), temperature=0.0, max_tokens=ARBITER_MAX_TOKENS)
    stripped = reply.strip()
    if stripped.upper().startswith("REJECT:"):
        reason = stripped.split(":", 1)[1].strip()
        return "REJECT:" + (reason.splitlines()[0] if reason else "")
    return spec.clean_reply(reply)


def write_reviewed_spec(feature: Feature, repo_map: dict, *, model: str | None = None,
                        reviewer: str | None = None, arbiter: str | None = None,
                        facts: str | None = None, check=None) -> ReviewedSpec:
    """Writer -> lint (+ check) -> reviewer -> (arbiter if needed) -> lint (+ check) again."""
    draft = spec.write_spec(feature, repo_map, model=model, facts=facts, check=check)
    res = ReviewedSpec(task_id=feature.task_id, draft=draft,
                       models={"writer": draft.model, "reviewer": review_model(reviewer),
                               "arbiter": arbiter or llm.model_for(ARBITER_STAGE)})
    if not draft.passed:
        return res  # lint failed after the writer's repair: no paid review of a broken draft

    try:
        res.issues = review(draft.text, model=reviewer)
    except (ValueError, llm.Truncated) as e:
        # Review unavailable (unusable or cut-off reply): keep the paid-for, lint-clean draft and say so.
        res.review_error = f"{type(e).__name__}: {e}"
        res.final_text = draft.text
        return res

    if not res.issues:
        res.final_text = draft.text
        return res

    res.arbiter_used = True
    try:
        out = arbitrate(feature, repo_map, draft.text, res.issues, model=arbiter)
    except llm.Truncated as e:
        res.arbiter_error = f"Truncated: {e}"
        res.final_text = draft.text  # keep the draft rather than lose the run
        return res
    if out.startswith("REJECT:"):
        res.rejected_reason = out[len("REJECT:"):].strip() or "no reason given"
        return res
    errs = [str(i) for i in spec_lint.errors_of(spec_lint.lint(out))]
    errs += [f"fact: {p}" for p in (check(out) if check else [])]
    if errs:
        res.revision_failed_lint = errs
        res.final_text = draft.text  # the revision broke the format: keep the lint-clean draft
    else:
        res.final_text = out
    return res


def write_files(res: ReviewedSpec, cand_dir: Path, *, force: bool = False) -> Path:
    """Write instruction.md (or instruction.rejected.md), the draft if it was revised, and spec_review.json."""
    cand_dir = Path(cand_dir)
    if res.passed:
        final = spec.SpecResult(res.task_id, res.final_text, spec_lint.lint(res.final_text),
                                res.draft.attempts, res.draft.model, res.draft.history)
        path = spec.write_files(final, cand_dir, force=force)
        if res.revised:
            (cand_dir / "instruction.draft.md").write_text(res.draft.text, encoding="utf-8", newline="\n")
    else:
        path = spec.write_files(res.draft, cand_dir, force=force) if not res.draft.passed else None
        if path is None:  # draft was fine but the arbiter rejected the feature
            path = cand_dir / "instruction.rejected.md"
            path.write_text(res.draft.text, encoding="utf-8", newline="\n")
    report = {
        "task_id": res.task_id, "prompt_version": PROMPT_VERSION, "models": res.models,
        "draft_passed_lint": res.draft.passed, "issues": res.issues, "review_error": res.review_error,
        "arbiter_used": res.arbiter_used, "arbiter_error": res.arbiter_error, "rejected_reason": res.rejected_reason,
        "revision_failed_lint": res.revision_failed_lint, "revised": res.revised, "passed": res.passed,
        "note": "Advisory only. Task validity is decided by Docker/Harbor runs, not by this review.",
    }
    (cand_dir / "spec_review.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                                encoding="utf-8", newline="\n")
    return path
