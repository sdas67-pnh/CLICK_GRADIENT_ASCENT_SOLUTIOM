"""Pipeline CLI.

    python -m factory.run run --repo ../click --n 5 --candidates 10 [--replay]   # stub for now
    python -m factory.run select --k 5
"""

from __future__ import annotations

import os
from pathlib import Path

import click


@click.group()
def cli() -> None:
    """Coding Task Factory."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv()


@cli.command()
@click.option("--repo", type=click.Path(path_type=Path), default=Path("click"), show_default=True)
@click.option("--out", type=click.Path(path_type=Path), default=Path("repo_map.json"), show_default=True)
def analyze(repo: Path, out: Path) -> None:
    """Stage 1: build repo_map.json with ast (free, no LLM)."""
    from factory.stages.analyzer import write_repo_map

    data = write_repo_map(repo, out)
    size = out.stat().st_size
    click.echo(f"wrote {out}: {size} bytes (~{size // 4} tokens), commit {data['base_commit']}, tag {data['tag']}")
    click.echo(f"public names: {len(data['public_api'])}, modules: {len(data['modules'])}, "
               f"param types: {len(data['param_types'])}, test functions: {data['tests']['total_test_functions']}")
    if not data["matches_pinned_commit"]:
        click.echo("WARNING: the checkout is not at the pinned commit in factory/config.py", err=True)


@cli.command()
@click.option("--repo-map", type=click.Path(exists=True, path_type=Path), default=Path("repo_map.json"), show_default=True)
@click.option("--out", type=click.Path(path_type=Path), default=Path("candidates"), show_default=True)
@click.option("--n", default=12, show_default=True, help="Ideas to ask for.")
@click.option("--model", default=None, help="Model ID (default: FACTORY_MODEL_IDEATOR or the default model).")
@click.option("--category", "categories", multiple=True,
              help="Only ask for this category (repeatable), e.g. --category cross_param_rule.")
@click.option("--min-per-category", default=2, show_default=True)
@click.option("--replay", is_flag=True, help="Answer from cache only (no API cost).")
def ideate(repo_map: Path, out: Path, n: int, model: str | None, categories: tuple[str, ...],
           min_per_category: int, replay: bool) -> None:
    """Stage 2: propose feature candidates (PAID LLM call unless cached)."""
    import json

    from factory import llm
    from factory.stages import ideator

    if replay:
        os.environ["FACTORY_REPLAY"] = "1"
    existing = ideator.existing_candidates(out)
    before = llm.spent_usd()
    bad = [c for c in categories if c not in ideator.CATEGORIES]
    if bad:
        raise click.BadParameter(f"unknown {bad}; choose from {list(ideator.CATEGORIES)}", param_hint="--category")
    result = ideator.ideate(json.loads(repo_map.read_text(encoding="utf-8")), n=n, model=model,
                            avoid=list(existing.values()), existing_ids=set(existing),
                            categories=list(categories) or None, min_per_category=min_per_category)
    report = ideator.write_candidates(result, out)
    click.echo(f"model {result.model}, attempts {result.attempts}, cost ${llm.spent_usd() - before:.6f}, "
               f"cache {llm.cache_stats()}")
    click.echo(f"written {len(report['written'])}, dropped {len(report['dropped'])}, per category {report['per_category']}")
    if report["categories_below_minimum"]:
        click.echo(f"WARNING: under 2 ideas for {report['categories_below_minimum']}", err=True)


@cli.command()
@click.option("--id", "task_id", required=True, help="Candidate id, e.g. click-json-type.")
@click.option("--repo-map", type=click.Path(exists=True, path_type=Path), default=Path("repo_map.json"), show_default=True)
@click.option("--candidates-dir", type=click.Path(path_type=Path), default=Path("candidates"), show_default=True)
@click.option("--model", default=None, help="Model ID (default: FACTORY_MODEL_SPEC or the default model).")
@click.option("--force", is_flag=True, help="Replace an existing instruction.md.")
@click.option("--review", is_flag=True, help="Add the independent reviewer and arbiter calls (up to 2 more LLM calls).")
@click.option("--review-model", default=None, help="Reviewer model (default: FACTORY_MODEL_SPEC_REVIEW or gemini-3.8-flash).")
@click.option("--arbiter-model", default=None, help="Arbiter model (default: FACTORY_MODEL_SPEC_ARBITER or the default model).")
@click.option("--replay", is_flag=True, help="Answer from cache only (no API cost).")
@click.option("--repo", type=click.Path(path_type=Path), default=Path("click"), show_default=True,
              help="The pinned click clone (for the context pack and the fact check).")
@click.option("--reader/--no-reader", default=True, show_default=True,
              help="First let the reader model turn the real source into a facts sheet.")
@click.option("--reader-model", default=None, help="Reader model (default: FACTORY_MODEL_READER or the main model).")
@click.option("--fact-check/--no-fact-check", default=True, show_default=True,
              help="Check error lines against the real click clone; a mismatch counts as an error.")
def spec(task_id: str, repo_map: Path, candidates_dir: Path, model: str | None, force: bool, review: bool,
         review_model: str | None, arbiter_model: str | None, replay: bool, repo: Path, reader: bool,
         reader_model: str | None, fact_check: bool) -> None:
    """Stage 3: write candidates/<id>/instruction.md (PAID LLM calls unless cached).

    Default flow: context pack (free) -> reader writes facts.md -> writer -> lint + fact check
    -> one repair call if needed."""
    import json

    from factory import llm
    from factory.stages import analyzer, factcheck
    from factory.stages import context as ctx_stage
    from factory.stages import reader as reader_stage
    from factory.stages import spec as spec_stage
    from factory.stages import spec_review

    if replay:
        os.environ["FACTORY_REPLAY"] = "1"
    cand = candidates_dir / task_id
    if not (cand / "feature.json").is_file():
        raise click.ClickException(f"{cand / 'feature.json'} not found")
    if (cand / "instruction.md").exists() and not force:
        raise click.ClickException(f"{cand / 'instruction.md'} already exists (use --force to replace it)")
    if (reader or fact_check) and not (repo / "src" / "click").is_dir():
        raise click.ClickException(f"click clone not found at {repo} (or use --no-reader --no-fact-check)")
    feature = spec_stage.load_feature(cand)
    before = llm.spent_usd()
    rmap = json.loads(repo_map.read_text(encoding="utf-8"))
    facts = None
    if reader:
        ctx_path, _ = ctx_stage.write_context(repo, feature, cand, analyzer._git(repo, "rev-parse", "HEAD"))
        facts = reader_stage.read_facts(feature, ctx_path.read_text(encoding="utf-8"), model=reader_model)
        (cand / "facts.md").write_text(facts + "\n", encoding="utf-8", newline="\n")
        click.echo(f"reader: wrote {cand / 'facts.md'} (from {ctx_path.name})")
    check = (lambda text: factcheck.check_all(text, repo)) if fact_check else None
    if review:
        res = spec_review.write_reviewed_spec(feature, rmap, model=model, reviewer=review_model, arbiter=arbiter_model,
                                              facts=facts, check=check)
        path = spec_review.write_files(res, cand, force=force)
        click.echo(f"{path} | models {res.models} | cost ${llm.spent_usd() - before:.6f}")
        click.echo(f"  draft lint ok: {res.draft.passed}, review issues: {len(res.issues)}, "
                   f"arbiter used: {res.arbiter_used}, revised: {res.revised}")
        if res.review_error:
            click.echo(f"  review unavailable, kept the draft: {res.review_error}")
        if res.arbiter_error:
            click.echo(f"  arbiter unavailable, kept the draft: {res.arbiter_error}")
        click.echo(f"  cache: {llm.cache_stats()}")
        if res.revision_failed_lint:
            click.echo("  arbiter's revision failed lint, kept the draft")
        if not res.passed:
            raise click.ClickException(f"spec not accepted: {res.rejected_reason or 'draft failed lint'} (see spec_review.json)")
        return
    result = spec_stage.write_spec(feature, rmap, model=model, facts=facts, check=check)
    path = spec_stage.write_files(result, cand, force=force)
    click.echo(f"{path} | model {result.model} | attempts {result.attempts} | cost ${llm.spent_usd() - before:.6f}"
               f" | cache {llm.cache_stats()}")
    for issue in result.issues:
        click.echo(f"  {issue}")
    for p in result.check_problems:
        click.echo(f"  [error] fact: {p}")
    if not result.passed:
        raise click.ClickException("spec failed lint or fact check: saved as instruction.rejected.md (see spec_lint.json)")


@cli.command()
@click.option("--id", "task_id", required=True, help="Candidate id.")
@click.option("--repo", type=click.Path(path_type=Path), default=Path("click"), show_default=True)
@click.option("--candidates-dir", type=click.Path(path_type=Path), default=Path("candidates"), show_default=True)
@click.option("--model", default=None, help="Model ID (default: FACTORY_MODEL_SOLUTION or the main model).")
@click.option("--suite/--no-suite", default=True, show_default=True,
              help="Also run click's existing tests (stress excluded) against the patched copy.")
@click.option("--force", is_flag=True, help="Replace an existing solution/solution.patch.")
@click.option("--replay", is_flag=True, help="Answer from cache only (no API cost).")
def solution(task_id: str, repo: Path, candidates_dir: Path, model: str | None, suite: bool, force: bool,
             replay: bool) -> None:
    """Stage 4a: write candidates/<id>/solution/solution.patch (PAID LLM calls unless cached).

    Runs the spec's examples (model-written code) and optionally click's tests in a temp copy."""
    from factory import llm
    from factory.stages import solution as sol
    from factory.stages import spec as spec_stage

    if replay:
        os.environ["FACTORY_REPLAY"] = "1"
    cand = candidates_dir / task_id
    if not (cand / "instruction.md").is_file():
        raise click.ClickException(f"{cand / 'instruction.md'} not found (run `spec` first)")
    if (cand / "solution" / "solution.patch").exists() and not force:
        raise click.ClickException(f"{cand / 'solution' / 'solution.patch'} already exists (use --force)")
    if not (repo / "src" / "click").is_dir():
        raise click.ClickException(f"click clone not found at {repo}")
    facts = (cand / "facts.md").read_text(encoding="utf-8") if (cand / "facts.md").is_file() else None
    before = llm.spent_usd()
    res = sol.write_solution(spec_stage.load_feature(cand), (cand / "instruction.md").read_text(encoding="utf-8"),
                             repo, facts=facts, model=model, run_suite=suite)
    path = sol.write_files(res, cand, force=force)
    c = res.check
    click.echo(f"{path} | model {res.model} | attempts {res.attempts} | cost ${llm.spent_usd() - before:.6f} "
               f"| cache {llm.cache_stats()}")
    click.echo(f"  applied: {c.applied}, examples: {c.examples_total - len(c.examples_failed)}/{c.examples_total} passed, "
               f"click tests: {'not run' if not c.suite_ran else ('OK' if c.suite_ok else 'FAILED')} ({c.suite_summary})")
    for p in c.problems():
        click.echo(f"  [error] {p[:400]}")
    if not res.passed:
        raise click.ClickException("solution failed the local check: saved as solution.rejected.patch (see solution_report.json)")


@cli.command()
@click.option("--id", "task_id", required=True, help="Candidate id.")
@click.option("--repo", type=click.Path(path_type=Path), default=Path("click"), show_default=True)
@click.option("--repo-map", type=click.Path(exists=True, path_type=Path), default=Path("repo_map.json"), show_default=True)
@click.option("--candidates-dir", type=click.Path(path_type=Path), default=Path("candidates"), show_default=True)
@click.option("--model", default=None, help="Model ID (default: FACTORY_MODEL_TESTS or the main model).")
@click.option("--check-nop/--no-check-nop", default=True, show_default=True,
              help="Run generated tests against unpatched click to confirm they collect and fail (nop=0.0).")
@click.option("--force", is_flag=True, help="Replace an existing tests/test_feature.py.")
@click.option("--replay", is_flag=True, help="Answer from cache only (no API cost).")
def tests(task_id: str, repo: Path, repo_map: Path, candidates_dir: Path, model: str | None,
          check_nop: bool, force: bool, replay: bool) -> None:
    """Stage 4b: blind test agent -> candidates/<id>/tests/ (PAID LLM calls unless cached).

    Strictly blind: reads ONLY instruction.md and public API summary from repo_map.json."""
    import json

    from factory import llm
    from factory.stages import tests_agent

    if replay:
        os.environ["FACTORY_REPLAY"] = "1"
    cand = candidates_dir / task_id
    if not (cand / "instruction.md").is_file():
        raise click.ClickException(f"{cand / 'instruction.md'} not found (run `spec` first)")
    if (cand / "tests" / tests_agent.TEST_FILE_NAME).exists() and not force:
        raise click.ClickException(f"{cand / 'tests' / tests_agent.TEST_FILE_NAME} already exists (use --force)")
    if check_nop and not (repo / "src" / "click").is_dir():
        raise click.ClickException(f"click clone not found at {repo} (or use --no-check-nop)")

    before = llm.spent_usd()
    rmap = json.loads(repo_map.read_text(encoding="utf-8"))
    spec_text = (cand / "instruction.md").read_text(encoding="utf-8")
    res = tests_agent.write_tests(task_id, spec_text, rmap, repo=repo if check_nop else None,
                                  model=model, check_nop=check_nop)
    path = tests_agent.write_files(res, cand, force=force)
    click.echo(f"{path} | model {res.model} | attempts {res.attempts} | cost ${llm.spent_usd() - before:.6f} "
               f"| cache {llm.cache_stats()}")
    nop_note = "not run" if not res.nop.ran else f"{len(res.nop.failed_on_nop)}/{len(res.nop.collected)} failed on nop"
    click.echo(f"  tests: {len(res.test_names)}, fail_to_pass: {len(res.fail_to_pass)}, nop pre-check: {nop_note}")
    for p in list(res.lint_errors) + res.nop.problems():
        click.echo(f"  [error] {p[:400]}")
    if not res.passed:
        raise click.ClickException("blind tests failed lint or nop pre-check: saved as test_feature.rejected.py (see tests_report.json)")


@cli.command()
@click.option("--id", "task_id", required=True, help="Candidate id.")
@click.option("--repo", type=click.Path(path_type=Path), default=Path("click"), show_default=True)
@click.option("--candidates-dir", type=click.Path(path_type=Path), default=Path("candidates"), show_default=True)
def context(task_id: str, repo: Path, candidates_dir: Path) -> None:
    """Write candidates/<id>/context.md: real source of the code the feature mentions (free, no LLM)."""
    from factory.stages import analyzer
    from factory.stages import context as ctx_stage
    from factory.stages import spec as spec_stage

    cand = candidates_dir / task_id
    if not (cand / "feature.json").is_file():
        raise click.ClickException(f"{cand / 'feature.json'} not found")
    commit = analyzer._git(repo, "rev-parse", "HEAD")
    path, excerpts = ctx_stage.write_context(repo, spec_stage.load_feature(cand), cand, commit)
    click.echo(f"wrote {path}: {path.stat().st_size} bytes, {len(excerpts)} excerpts")
    for ex in excerpts:
        click.echo(f"  {ex.path}: {ex.qualname} ({ex.end - ex.start + 1} lines)")


@cli.command()
@click.option("--id", "task_id", required=True, help="Candidate id.")
@click.option("--repo", type=click.Path(path_type=Path), default=Path("click"), show_default=True)
@click.option("--repo-map", type=click.Path(exists=True, path_type=Path), default=Path("repo_map.json"), show_default=True)
@click.option("--candidates-dir", type=click.Path(path_type=Path), default=Path("candidates"), show_default=True)
@click.option("--out", type=click.Path(path_type=Path), default=Path("compare"), show_default=True)
@click.option("--main", "main_model", default=None, help="Main model (default: the pipeline's main model).")
@click.option("--backup", "backup_model", default=None, help="Second model (default: the pipeline's backup model).")
@click.option("--variant", "keys", multiple=True,
              type=click.Choice(["main", "backup", "main->backup", "backup->main", "main->main"]),
              help="Only these variants (repeatable). Default: all five.")
def compare(task_id: str, repo: Path, repo_map: Path, candidates_dir: Path, out: Path,
            main_model: str | None, backup_model: str | None, keys: tuple[str, ...]) -> None:
    """Write one spec 4 ways (each model alone, and reader->writer both ways) and compare (PAID unless cached)."""
    import json

    from factory import compare as cmp
    from factory import llm
    from factory.stages import spec as spec_stage

    cand = candidates_dir / task_id
    if not (cand / "feature.json").is_file():
        raise click.ClickException(f"{cand / 'feature.json'} not found")
    results = cmp.run(spec_stage.load_feature(cand), json.loads(repo_map.read_text(encoding="utf-8")), repo,
                      out / task_id, main=main_model or llm.DEFAULT_MODEL, backup=backup_model or llm.BACKUP_MODEL,
                      keys=list(keys) or None)
    click.echo(cmp.table(results))
    for r in results:
        for p in r.fact_problems:
            click.echo(f"  {r.name}: {p}")
    click.echo(f"written to {out / task_id} | cache {llm.cache_stats()}")


@cli.command()
@click.option("--id", "task_id", required=True)
@click.option("--candidates-dir", type=click.Path(path_type=Path), default=Path("candidates"), show_default=True)
def lint_spec(task_id: str, candidates_dir: Path) -> None:
    """Lint an existing candidates/<id>/instruction.md (free, no LLM)."""
    from factory.stages import spec_lint

    path = candidates_dir / task_id / "instruction.md"
    if not path.is_file():
        raise click.ClickException(f"{path} not found")
    issues = spec_lint.lint(path.read_text(encoding="utf-8"))
    for issue in issues:
        click.echo(str(issue))
    click.echo("OK" if not spec_lint.errors_of(issues) else "FAILED")


@cli.command()
@click.option("--repo", type=click.Path(path_type=Path), default=Path("click"), show_default=True)
@click.option("--n", default=5, show_default=True, help="Tasks to keep (one per category).")
@click.option("--candidates", default=10, show_default=True, help="Ideas to ask the ideator for if candidates/ is empty.")
@click.option("--candidates-dir", type=click.Path(path_type=Path), default=Path("candidates"), show_default=True)
@click.option("--repo-map", type=click.Path(path_type=Path), default=Path("repo_map.json"), show_default=True)
@click.option("--id", "ids", multiple=True, help="Only these candidates (repeatable). Default: all.")
@click.option("--replay", is_flag=True, help="Answer LLM calls from cache only (no API cost, no key needed).")
@click.option("--force", is_flag=True,
              help="Regenerate spec/solution/tests even if they exist (PAID unless cached; overwrites manual fixes).")
@click.option("--quality/--no-quality", default=True, show_default=True,
              help="Run the free local checks (oracle, flakiness, mutation/coverage). Takes a few minutes.")
@click.pass_context
def run(ctx: click.Context, repo: Path, n: int, candidates: int, candidates_dir: Path, repo_map: Path,
        ids: tuple[str, ...], replay: bool, force: bool, quality: bool) -> None:
    """The whole pipeline in one command.

    analyze -> ideate (only if no candidates) -> per candidate: spec -> solution -> tests (each skipped when its
    output exists, unless --force) -> free local checks -> category-first selection -> evidence/report.md.
    Paid LLM calls happen only for missing outputs and never with --replay. Docker/Harbor validation is separate
    (scripts/build_harbor_tasks.py); its evidence/<id>/run_result.json is picked up by the selection and the report.
    """
    from factory import llm, pipeline, report as report_mod

    if replay:
        os.environ["FACTORY_REPLAY"] = "1"
    root = Path.cwd()
    spent0 = llm.spent_usd()
    log = pipeline.RunLog(root, ids=list(ids), replay=replay, force=force, quality=quality, n=n)
    click.echo(f"[run] run_id {log.run_id} (events: {log.path})")
    if not repo_map.is_file():
        with log.step("analyze"):
            ctx.invoke(analyze, repo=repo, out=repo_map)
    if not candidates_dir.is_dir() or not pipeline.candidate_ids(candidates_dir):
        click.echo(f"[run] no candidates yet: ideating {candidates} ideas (PAID unless --replay)")
        with log.step("ideate", n=candidates):
            ctx.invoke(ideate, repo_map=repo_map, out=candidates_dir, n=candidates, replay=replay)
    targets = list(ids) or pipeline.candidate_ids(candidates_dir)

    status: dict[str, dict[str, str]] = {}
    for tid in targets:
        cand = candidates_dir / tid
        row: dict[str, str] = {}
        steps = [
            ("spec", cand / "instruction.md", spec, dict(repo_map=repo_map, repo=repo)),
            ("solution", cand / "solution" / "solution.patch", solution, dict(repo=repo)),
            ("tests", cand / "tests" / "test_feature.py", tests, dict(repo=repo, repo_map=repo_map)),
        ]
        for name, done, cmd, extra in steps:
            if done.is_file() and not force:
                row[name] = "kept"
                log.event("stage", task=tid, stage=name, status="kept")
                continue
            if name == "solution" and (cand / "solution" / "solution.rejected.patch").is_file() and not force:
                row[name] = "rejected earlier"
                log.event("stage", task=tid, stage=name, status="rejected earlier")
                break
            with log.step("stage", task=tid, stage=name) as rec:
                try:
                    ctx.invoke(cmd, task_id=tid, candidates_dir=candidates_dir, force=force, replay=replay, **extra)
                    row[name] = rec["status"] = "made"
                except click.ClickException as e:
                    row[name] = rec["status"] = f"FAILED: {e.format_message()[:80]}"
                except llm.LLMError as e:
                    row[name] = rec["status"] = f"FAILED: {type(e).__name__}"
                    rec["error"] = str(e)[:300]
            if row[name].startswith("FAILED"):
                break
        status[tid] = row

    if any(any(v.startswith("FAILED") for v in row.values()) for row in status.values()):
        raise click.ClickException("one or more candidate stages failed; see the run log")

    ready = [t for t in targets if (candidates_dir / t / "solution" / "solution.patch").is_file()
             and (candidates_dir / t / "tests" / "test_feature.py").is_file()]
    default_dir = candidates_dir.resolve() == (root / "candidates").resolve()
    if quality and ready and not default_dir:
        # scripts/*.py read <root>/candidates; running them here would check the wrong folder.
        raise click.ClickException(f"quality checks require candidates at {root / 'candidates'}")
    elif quality and ready:
        try:
            pipeline.run_quality_scripts(root, ready, repo=repo, echo=click.echo, log=log)
        except (RuntimeError, OSError) as e:
            raise click.ClickException(str(e)) from e
    with log.step("local_results"):
        results = pipeline.local_results(root, pipeline.candidate_ids(candidates_dir), candidates_dir, repo=repo)
    with log.step("select") as rec:
        try:
            sel = pipeline.select(root, results, k=n, candidates_dir=candidates_dir)
            rec["selected"] = sel["selected"]
        except ValueError as e:
            sel = None
            rec["status"] = f"skipped: {e}"
            click.echo(f"[run] selection not possible yet: {e}")
    secs = log.end(usd=round(llm.spent_usd() - spent0, 6), cache=llm.cache_stats(),
                   valid=sum(1 for r in results.values() if r["valid"]), candidates=len(results))
    out = report_mod.write_report(root, results, sel, candidates_dir)

    click.echo("\n" + f"{'candidate':34} {'spec':10} {'solution':16} {'tests':10} valid (source)")
    for tid in targets:
        r, s = results.get(tid, {}), status.get(tid, {})
        click.echo(f"{tid:34} {s.get('spec', '-'):10} {s.get('solution', '-'):16} {s.get('tests', '-'):10} "
                   f"{'yes' if r.get('valid') else 'no'} ({r.get('valid_source', '-')})")
    if sel:
        click.echo(f"\nselected ({n}): {', '.join(sel['selected'])}")
    click.echo(f"report: {out} | {secs:.0f}s | this run spent ${llm.spent_usd() - spent0:.6f} | cache {llm.cache_stats()}")


@cli.command()
@click.option("--candidates-dir", type=click.Path(path_type=Path), default=Path("candidates"), show_default=True)
@click.option("--repo", type=click.Path(path_type=Path), default=Path("click"), show_default=True)
@click.option("--n", default=5, show_default=True)
def report(candidates_dir: Path, repo: Path, n: int) -> None:
    """Rebuild evidence/selection.json and evidence/report.md from files on disk (free, no LLM, no checks)."""
    from factory import pipeline, report as report_mod

    root = Path.cwd()
    results = pipeline.local_results(root, pipeline.candidate_ids(candidates_dir), candidates_dir, repo=repo)
    try:
        sel = pipeline.select(root, results, k=n, candidates_dir=candidates_dir)
    except ValueError as e:
        sel = None
        click.echo(f"selection not possible yet: {e}")
    click.echo(f"wrote {report_mod.write_report(root, results, sel, candidates_dir)}")


@cli.command()
@click.option("--k", default=5, show_default=True)
@click.option("--tasks-dir", type=click.Path(path_type=Path), default=Path("candidates"), show_default=True)
@click.option("--results-dir", type=click.Path(path_type=Path), default=Path("evidence"), show_default=True)
def select(k: int, tasks_dir: Path, results_dir: Path) -> None:
    """Pick the k most different valid candidates (k-means on TF-IDF)."""
    from factory import diversity

    cands = diversity.load_candidates(tasks_dir, results_dir)
    sel = diversity.select_diverse(cands, k=k)
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "selection.json").write_text(sel.to_json(), encoding="utf-8", newline="\n")
    diversity.plot(cands, sel, results_dir / "clusters.png")
    click.echo(f"selected: {', '.join(sel.selected)}")


if __name__ == "__main__":
    cli()
