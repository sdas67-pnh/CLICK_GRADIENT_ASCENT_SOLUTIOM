"""Fact check (no LLM, free): compare a spec's error lines with what the REAL click prints.

The spec's own examples declare options (e.g. `@click.option("-v", "--verbose", ...)`). For each
declaration we ask the pinned click clone, in a separate process, what it prints after
"Invalid value for" (`Option.get_error_hint`). Every `Invalid value for X:` line in the spec must use
one of those hints. This caught a real bug: three models wrote `'-v'` where click prints
`'-v' / '--verbose'`, because the ideator's idea text contained the wrong line.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

_HINT_SCRIPT = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import click
out = {}
for decls in json.loads(sys.stdin.read()):
    try:
        out["\x00".join(decls)] = click.Option(decls).get_error_hint(None)
    except Exception as e:
        out["\x00".join(decls)] = None
print(json.dumps(out))
"""


def option_declarations(spec_text: str) -> list[list[str]]:
    """Leading string arguments of click.option(...) / option(...) / click.Option([...]) calls in the
    spec's python blocks."""
    found: list[list[str]] = []
    for block in re.findall(r"```python\n(.*?)```", spec_text, re.DOTALL):
        try:
            tree = ast.parse(block)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            decls: list[str] = []
            if name == "option":
                for a in node.args:
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        decls.append(a.value)
                    else:
                        break
            elif name == "Option" and node.args and isinstance(node.args[0], (ast.List, ast.Tuple)):
                decls = [e.value for e in node.args[0].elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            if decls and decls not in found:
                found.append(decls)
    return found


def real_hints(repo: Path, decls: list[list[str]]) -> dict[str, str | None]:
    if not decls:
        return {}
    r = subprocess.run([sys.executable, "-I", "-c", _HINT_SCRIPT, str(Path(repo) / "src")],
                       input=json.dumps(decls), capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError(f"could not ask the click clone for error hints: {r.stderr.strip()[:300]}")
    return json.loads(r.stdout)


def _example_strings(spec_text: str) -> list[str]:
    """All plain string constants in the spec's python blocks (adjacent literals are already joined by ast)."""
    out = []
    for block in re.findall(r"```python\n(.*?)```", spec_text, re.DOTALL):
        try:
            tree = ast.parse(block)
        except SyntaxError:
            continue
        out += [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    return out


def check_usage_blocks(spec_text: str) -> list[str]:
    """A usage error in click prints `Usage: ...`, then `Try '<prog> --help' for help.`, a blank line,
    then `Error: ...`. An expected output that skips the Try line is wrong (click-option-max-count,
    2026-12-03: the solution was right and the spec's own example failed)."""
    problems = []
    for s in _example_strings(spec_text):
        m = re.search(r"Usage: (\S+)[^\n]*\n(.*?)Error: ", s, re.DOTALL)
        if m and not re.search(r"Try '[^']*--help' for help\.", m.group(2)):
            problems.append(f"an expected output goes from `Usage: {m.group(1)} ...` to `Error:` without click's "
                            f"`Try '{m.group(1)} --help' for help.` line and the blank line after it")
    return problems


def check_all(spec_text: str, repo: Path) -> list[str]:
    return check_error_hints(spec_text, repo) + check_usage_blocks(spec_text)


def check_error_hints(spec_text: str, repo: Path) -> list[str]:
    """Problems found (empty list = every 'Invalid value for' line matches real click)."""
    decls = option_declarations(spec_text)
    hints = {h for h in real_hints(repo, decls).values() if h}
    if not hints:
        return []
    problems = []
    for used in sorted(set(re.findall(r"Invalid value for (.+?): ", spec_text))):
        if used not in hints:
            problems.append(f"spec says `Invalid value for {used}:` but real click prints one of: "
                            + ", ".join(f"`Invalid value for {h}:`" for h in sorted(hints)))
    return problems
