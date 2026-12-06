"""Load versioned prompt templates from prompts/ and fill their {{placeholders}}."""

from __future__ import annotations

import re
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
_TOKEN = re.compile(r"\{\{(\w+)\}\}")


def load(name: str, version: str = "v1") -> str:
    path = PROMPTS_DIR / f"{name}_{version}.md"
    if not path.is_file():
        raise FileNotFoundError(f"prompt template not found: {path}")
    return path.read_text(encoding="utf-8")


def render(template: str, **values: object) -> str:
    """Single-pass substitution, so text inserted for one placeholder is never re-processed.

    Raises KeyError if the template uses a placeholder with no value, or a value is never used.
    """
    used = set(_TOKEN.findall(template))
    missing = used - values.keys()
    unused = values.keys() - used
    if missing or unused:
        raise KeyError(f"prompt placeholders: missing={sorted(missing)} unused={sorted(unused)}")
    return _TOKEN.sub(lambda m: str(values[m.group(1)]), template)
