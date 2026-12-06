"""Compare ways of writing one spec, side by side.

Variants (main = openai/gpt-6-luna, backup = google/gemini-3.8-flash by default):
  single:<A>              model A writes the spec alone
  read:<A>->write:<B>     model A reads the real source (context pack) and writes a facts sheet;
                          model B thinks and writes the spec using those facts
Run order: main alone, backup alone, main->backup, backup->main, main->main.

Every variant is judged the same way, all free and deterministic: spec lint, the error-line fact check
against the real click clone, words, output tokens and dollars (from the ledger rows the variant added).
The backup failover is switched off here, so each variant really uses the models it names.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from factory import llm
from factory.schemas import Feature
from factory.stages import context as context_stage
from factory.stages import factcheck, reader, spec, spec_lint


@dataclass
class VariantResult:
    name: str
    reader_model: str | None
    writer_model: str
    lint_ok: bool = False
    lint_errors: list[str] = field(default_factory=list)
    attempts: int = 0
    fact_problems: list[str] = field(default_factory=list)
    fact_lines: int = 0           # "Invalid value for" lines the fact check could verify (0 = n/a)
    corrections: str = ""         # the reader's "Corrections to the idea" section
    words: int = 0
    calls: int = 0
    tokens_out: int = 0
    usd: float = 0.0
    error: str = ""


VARIANT_KEYS = ["main", "backup", "main->backup", "backup->main", "main->main"]


def variants(main: str, backup: str, keys: list[str] | None = None) -> list[tuple[str | None, str]]:
    table = {"main": (None, main), "backup": (None, backup), "main->backup": (main, backup),
             "backup->main": (backup, main), "main->main": (main, main)}
    return [table[k] for k in (keys or VARIANT_KEYS)]


def _label(reader_model: str | None, writer_model: str) -> str:
    short = lambda m: m.split("/", 1)[-1]  # noqa: E731
    return f"single:{short(writer_model)}" if reader_model is None else f"read:{short(reader_model)}->write:{short(writer_model)}"


def run(feature: Feature, repo_map: dict, repo: Path, out_dir: Path, *, main: str, backup: str,
        keys: list[str] | None = None) -> list[VariantResult]:
    os.environ["FACTORY_FALLBACK_MODEL"] = "none"
    out_dir.mkdir(parents=True, exist_ok=True)
    ctx = context_stage.render(context_stage.extract(repo, feature), feature, None)
    results = []
    for reader_model, writer_model in variants(main, backup, keys):
        res = VariantResult(_label(reader_model, writer_model), reader_model, writer_model)
        vdir = out_dir / re.sub(r"[^A-Za-z0-9.-]+", "_", res.name)
        vdir.mkdir(parents=True, exist_ok=True)
        before = len(llm._read_ledger())
        try:
            facts = None
            if reader_model:
                facts = reader.read_facts(feature, ctx, model=reader_model)
                (vdir / "facts.md").write_text(facts + "\n", encoding="utf-8", newline="\n")
                m = re.search(r"#+\s*Corrections to the idea\s*\n(.*?)(?:\n#|\Z)", facts, re.DOTALL)
                res.corrections = m.group(1).strip() if m else ""
            sr = spec.write_spec(feature, repo_map, model=writer_model, facts=facts)
            (vdir / "instruction.md").write_text(sr.text, encoding="utf-8", newline="\n")
            res.lint_ok, res.attempts = sr.passed, sr.attempts
            res.lint_errors = [str(i) for i in spec_lint.errors_of(sr.issues)]
            res.fact_problems = factcheck.check_all(sr.text, repo)
            if factcheck.option_declarations(sr.text):
                res.fact_lines = len(set(re.findall(r"Invalid value for (.+?): ", sr.text)))
            res.words = len(re.findall(r"\w+", sr.text))
        except llm.LLMError as e:
            res.error = f"{type(e).__name__}: {e}"
        rows = llm._read_ledger()[before:]
        res.calls = len(rows)
        res.tokens_out = sum(int(r["tokens_out"]) for r in rows)
        res.usd = round(sum(float(r["usd"]) for r in rows), 6)
        results.append(res)
    (out_dir / "compare.json").write_text(json.dumps([asdict(r) for r in results], indent=2) + "\n",
                                          encoding="utf-8", newline="\n")
    (out_dir / "compare.md").write_text(table(results), encoding="utf-8", newline="\n")
    return results


def table(results: list[VariantResult]) -> str:
    lines = ["| Variant | Lint | Fact check | Attempts | Words | New paid calls | Output tokens | Cost |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in results:
        if r.error:
            lines.append(f"| {r.name} | error: {r.error[:60]} | | | | {r.calls} | {r.tokens_out} | ${r.usd:.4f} |")
            continue
        fact = (f"{len(r.fact_problems)} wrong" if r.fact_problems
                else f"OK ({r.fact_lines} line{'s' if r.fact_lines != 1 else ''})" if r.fact_lines else "n/a")
        lines.append(f"| {r.name} | {'OK' if r.lint_ok else 'FAIL'} | {fact} | {r.attempts} | {r.words} | "
                     f"{r.calls} | {r.tokens_out} | ${r.usd:.4f} |")
    lines.append("")
    lines.append("New paid calls / cost count only calls made in this run; answers already in the cache are free.")
    return "\n".join(lines) + "\n"
