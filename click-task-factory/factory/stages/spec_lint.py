"""Spec lint: deterministic checks on an instruction.md. No LLM, free.

A spec is the only thing the evaluated agent sees, and the only thing the blind test agent sees.
So it must be complete in shape, must not leak tests or solution paths, and must give exact
error messages. This lint checks the shape and the leaks, not whether the content is right
(only a Docker run can show that).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

SECTIONS = ["Summary", "API", "Behaviour", "Errors", "Examples", "Constraints"]
MIN_WORDS = 150
MAX_WORDS = 1800

LEAKS = [
    (r"\btest_\w+", "mentions a test name ({m!r})"),
    (r"\b(?:tests?|testing)/", "mentions a tests folder ({m!r})"),
    (r"\bpytest\b", "mentions pytest"),
    (r"\bfail_to_pass\b|\bpass_to_pass\b", "mentions the grading lists ({m!r})"),
    (r"\bhidden tests?\b|\bgrader\b|\bgrading\b", "mentions grading ({m!r})"),
    (r"src/click/[\w/]+\.py", "mentions a repository file path ({m!r})"),
]
PLACEHOLDERS = r"\bTODO\b|\bTBD\b|\bFIXME\b|to be decided|lorem ipsum"
# An Errors bullet that names an exception class or says "raise" describes a real error and must give
# its exact message. Bullets without one (e.g. "validation runs in this order: ...") are notes.
EXCEPTION_MENTION = r"\b[A-Z]\w*(?:Error|Exception|Parameter|Abort|Exit)\b|\braise[sd]?\b"


@dataclass(frozen=True)
class Issue:
    severity: str  # "error" or "warning"
    code: str
    message: str

    def __str__(self) -> str:
        return f"[{self.severity}] {self.code}: {self.message}"


def sections(text: str) -> dict[str, str]:
    """Level-2 sections by heading name -> body text (code fences are respected)."""
    out: dict[str, list[str]] = {}
    current = None
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        m = None if in_fence else re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            current = m.group(1)
            out[current] = []
        elif current is not None:
            out[current].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def _headings(text: str) -> list[str]:
    in_fence, names = False, []
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence and (m := re.match(r"^##\s+(.+?)\s*$", line)):
            names.append(m.group(1))
    return names


def _bullets(section: str) -> list[str]:
    """Bullet items with their wrapped continuation lines joined, so a message that wraps onto the
    next line still belongs to its bullet."""
    items: list[str] = []
    for line in section.splitlines():
        if re.match(r"^\s*[-*]\s+", line):
            items.append(line.strip())
        elif line.strip() and items:
            items[-1] += " " + line.strip()
    return items


def lint(text: str) -> list[Issue]:
    issues: list[Issue] = []

    def err(code: str, msg: str) -> None:
        issues.append(Issue("error", code, msg))

    def warn(code: str, msg: str) -> None:
        issues.append(Issue("warning", code, msg))

    if not re.search(r"^#\s+\S", text, re.MULTILINE):
        err("no-title", "missing a level-1 title ('# <Title>')")

    found = _headings(text)
    missing = [s for s in SECTIONS if s not in found]
    if missing:
        err("missing-section", f"missing section(s): {', '.join(missing)}")
    else:
        order = [h for h in found if h in SECTIONS]
        if order != SECTIONS:
            err("section-order", f"sections must appear exactly once in this order: {', '.join(SECTIONS)}")

    body = sections(text)

    words = len(re.findall(r"\w+", text))
    if words < MIN_WORDS:
        err("too-short", f"only {words} words; a usable spec needs at least {MIN_WORDS}")
    elif words > MAX_WORDS:
        warn("too-long", f"{words} words; over {MAX_WORDS} is hard to follow")

    for pattern, template in LEAKS:
        if m := re.search(pattern, text, re.IGNORECASE):
            err("leak", template.format(m=m.group(0)))

    if m := re.search(PLACEHOLDERS, text, re.IGNORECASE):
        err("placeholder", f"contains unfinished text ({m.group(0)!r})")

    api = body.get("API", "")
    if api and not re.search(r"`[^`]*\([^`]*\)[^`]*`|```[\s\S]*?\([\s\S]*?```", api):
        err("api-signature", "the API section shows no signature (a code span or block containing parentheses)")

    errors = body.get("Errors", "")
    if errors:
        bullets = _bullets(errors)
        if not bullets:
            err("errors-format", "the Errors section must be a bullet list")
        else:
            for ln in bullets:
                if re.search(r"no new errors", ln, re.IGNORECASE):
                    continue
                if not re.search(EXCEPTION_MENTION, ln):
                    continue  # a note about errors (e.g. the order checks run in), not an error itself
                spans = re.findall(r"`([^`]+)`", ln)
                # A message is a sentence: it contains whitespace. Identifiers such as `max_count`,
                # `count=True`, `-v`, `TypeError` or `click.BadParameter` do not count.
                if not any(len(s) >= 6 and re.search(r"\s", s) for s in spans):
                    err("error-message", f"an error bullet gives no exact message in backticks: {ln.strip()[:90]!r}")
                if re.search(r"<[^>]+>|\.\.\.", " ".join(spans)):
                    err("error-placeholder", f"an error message contains a placeholder (<...> or ...): {ln.strip()[:90]!r}")

    examples = body.get("Examples", "")
    if examples and not re.search(r"```python[\s\S]*?```", examples):
        err("no-example", "the Examples section has no ```python code block")

    constraints = body.get("Constraints", "")
    if constraints and not re.search(r"unchanged|existing|backward|not (?:use|pass)|identical", constraints, re.IGNORECASE):
        warn("constraints", "the Constraints section does not say that existing behaviour stays unchanged")

    behaviour = body.get("Behaviour", "")
    if behaviour and len(re.findall(r"^\s*\d+[.)]\s+", behaviour, re.MULTILINE)) < 3:
        warn("behaviour-rules", "the Behaviour section has fewer than 3 numbered rules")

    return issues


def errors_of(issues: list[Issue]) -> list[Issue]:
    return [i for i in issues if i.severity == "error"]


def ok(text: str) -> bool:
    return not errors_of(lint(text))
