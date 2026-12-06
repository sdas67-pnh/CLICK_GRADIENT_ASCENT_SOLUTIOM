"""Stage 2: feature ideator (LLM).

repo_map.json -> candidates/<task_id>/feature.json (one per idea), plus candidates/ideation_report.json.

The model's answer is untrusted: it is parsed, validated against schemas.Feature, de-duplicated,
and anything invalid is dropped with a recorded reason. One retry if the JSON is unusable.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from factory import llm, prompts, schemas
from factory.schemas import Feature

PROMPT_VERSION = "v1"
STAGE = "ideator"
MAX_TOKENS = 48000  # reasoning tokens count against this too; 16000 was all consumed by thinking on deepseek-v4.1-flash

CATEGORIES: dict[str, str] = {
    "parsing": "A new parameter type, or a new way to convert a command-line string into a Python value.",
    "cross_param_rule": "A rule that relates two or more parameters: conflicts, dependencies, or groups of options.",
    "dispatch": "How a group finds and invokes its subcommands: aliases, name resolution, chaining.",
    "output_format": "What help, usage or error output looks like: exact text layout and wording.",
    "modify_existing": "Extend the behaviour of an existing public API, keeping the old behaviour as the default.",
}

# The five planned seed features. The ideator is told not to repeat them (they are added separately).
SEED_TITLES = [
    "click.Duration parameter type (1h30m -> timedelta)",
    "Mutually exclusive / required-together options (exclusive_with=, requires=)",
    "Command aliases in groups (@group.command(aliases=[...]))",
    "Grouped help sections (section='Admin')",
    "Choice(..., allow_prefix=True)",
]


class IdeationError(Exception):
    """The model's answer could not be turned into any valid feature, even after one retry."""


@dataclass
class IdeationResult:
    features: list[Feature]
    dropped: list[dict] = field(default_factory=list)
    attempts: int = 1
    model: str = ""

    def per_category(self) -> dict[str, int]:
        counts = {c: 0 for c in CATEGORIES}
        for f in self.features:
            counts[f.category] = counts.get(f.category, 0) + 1
        return counts


# ----------------------------------------------------------------------------- prompt

def _compact_map(repo_map: dict) -> str:
    """Repo map without the per-file test list (not needed for ideation), as compact JSON."""
    m = dict(repo_map)
    if "tests" in m:
        m["tests"] = {"total_test_functions": m["tests"].get("total_test_functions")}
    return json.dumps(m, separators=(",", ":"), ensure_ascii=False)


def build_prompt(repo_map: dict, *, n: int = 12, min_per_category: int = 2,
                 avoid: list[str] | None = None, categories: list[str] | None = None) -> str:
    template = prompts.load("ideator", PROMPT_VERSION)
    avoid_list = list(SEED_TITLES) + list(avoid or [])
    chosen = {k: v for k, v in CATEGORIES.items() if categories is None or k in categories}
    if not chosen:
        raise ValueError(f"no valid categories in {categories!r}; choose from {list(CATEGORIES)}")
    return prompts.render(
        template,
        repo_map=_compact_map(repo_map),
        n=n,
        min_per_category=min_per_category,
        categories="\n".join(f"- `{k}`: {v}" for k, v in chosen.items()),
        avoid="\n".join(f"- {a}" for a in avoid_list),
    )


# ----------------------------------------------------------------------------- parsing

def extract_json(text: str) -> object:
    """Parse JSON from a model reply, tolerating ```json fences and stray prose around it."""
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else text
    starts = [i for i in (candidate.find("{"), candidate.find("[")) if i != -1]
    if not starts:
        raise ValueError("no JSON object or array found in the reply")
    start = min(starts)
    end = max(candidate.rfind("}"), candidate.rfind("]"))
    if end < start:
        raise ValueError("unterminated JSON in the reply")
    return json.loads(candidate[start:end + 1])


def parse_features(text: str) -> tuple[list[Feature], list[dict]]:
    """Valid Features plus dropped items with reasons. Raises ValueError if the reply has no usable JSON list."""
    data = extract_json(text)
    items = data.get("features") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ValueError("expected a JSON object with a 'features' list")

    kept: list[Feature] = []
    dropped: list[dict] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            dropped.append({"index": i, "reason": "not a JSON object"})
            continue
        item = {k: v for k, v in item.items() if k in Feature.model_fields}
        item["prompt_version"] = PROMPT_VERSION  # set by us, not by the model
        try:
            kept.append(Feature.model_validate(item))
        except ValidationError as e:
            errs = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())
            dropped.append({"index": i, "task_id": item.get("task_id"), "reason": f"schema: {errs}"})
    return kept, dropped


def _norm(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def dedupe(features: list[Feature], existing_ids: set[str] = frozenset()) -> tuple[list[Feature], list[dict]]:
    """Drop repeated task_ids or titles (within this batch, or already on disk)."""
    seen_ids, seen_titles = set(existing_ids), set()
    kept, dropped = [], []
    for f in features:
        if f.task_id in seen_ids:
            dropped.append({"task_id": f.task_id, "reason": "duplicate task_id"})
        elif _norm(f.title) in seen_titles:
            dropped.append({"task_id": f.task_id, "reason": "duplicate title"})
        else:
            seen_ids.add(f.task_id)
            seen_titles.add(_norm(f.title))
            kept.append(f)
    return kept, dropped


# ----------------------------------------------------------------------------- stage

def ideate(repo_map: dict, *, n: int = 12, min_per_category: int = 2, model: str | None = None,
           temperature: float = 0.7, avoid: list[str] | None = None,
           existing_ids: set[str] = frozenset(), categories: list[str] | None = None) -> IdeationResult:
    """One LLM call (two if the first reply is unusable). Paid unless the answer is cached.

    `categories` restricts the request to some categories (e.g. to fill the gaps of an earlier run).
    """
    model = model or llm.model_for(STAGE)
    system = prompts.load("system", "v1")
    prompt = build_prompt(repo_map, n=n, min_per_category=min_per_category, avoid=avoid, categories=categories)

    attempts = 0
    last_error = ""
    for attempt_prompt in (prompt, None):
        if attempt_prompt is None:  # the retry: same prompt plus the reason the first reply failed
            attempt_prompt = (prompt + "\n\n# Retry\n\nYour previous reply could not be used: "
                              f"{last_error}. Reply again with only the JSON object described above.")
        attempts += 1
        text = llm.call(attempt_prompt, model=model, stage=STAGE, system=system,
                        temperature=temperature, max_tokens=MAX_TOKENS)
        try:
            features, dropped = parse_features(text)
        except (ValueError, json.JSONDecodeError) as e:
            last_error = str(e)
            continue
        if not features:
            last_error = f"none of the {len(dropped)} items matched the required fields"
            continue
        kept, dup = dedupe(features, set(existing_ids))
        return IdeationResult(features=kept, dropped=dropped + dup, attempts=attempts, model=model)

    raise IdeationError(f"ideator reply unusable after {attempts} attempts: {last_error}")


def existing_candidates(out_dir: Path) -> dict[str, str]:
    """task_id -> title for candidates already on disk."""
    found = {}
    for p in sorted(Path(out_dir).glob("*/feature.json")):
        try:
            f = schemas.load(Feature, p)
        except (ValidationError, ValueError):
            continue
        found[f.task_id] = f.title
    return found


def write_candidates(result: IdeationResult, out_dir: Path) -> dict:
    """Write candidates/<id>/feature.json for each new feature (never overwrites) and an ideation report."""
    out_dir = Path(out_dir)
    written, skipped = [], []
    for f in result.features:
        path = out_dir / f.task_id / "feature.json"
        if path.exists():
            skipped.append(f.task_id)
            continue
        schemas.save(f, path)
        written.append(f.task_id)

    report = {
        "prompt_version": PROMPT_VERSION,
        "model": result.model,
        "attempts": result.attempts,
        "written": written,
        "skipped_existing": skipped,
        "dropped": result.dropped,
        "per_category": result.per_category(),
        "categories_below_minimum": [c for c, n in result.per_category().items() if n < 2],
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "ideation_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    return report
