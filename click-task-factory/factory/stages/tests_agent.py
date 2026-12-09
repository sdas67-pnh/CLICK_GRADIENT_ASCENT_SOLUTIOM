"""Stage 4b: blind test agent (LLM) + static lint + unpatched baseline (nop) pre-check.

candidates/<id>/instruction.md + repo_map.json (public API only) -> candidates/<id>/tests/

Blind wall:
- This module NEVER reads solution.patch, context.md, facts.md, or feature.json's files_touched.
- Its inputs are strictly `instruction.md` and a filtered public-API summary from `repo_map.json`.
- When `check_nop=True` and `repo` is provided, it runs the generated tests in a temp folder against
  the UNPATCHED pinned click clone (`PYTHONPATH=<repo>/src`) to verify clean pytest collection and
  that every test fails before any solution is applied (`nop` = 0.0).
- Validity is still decided solely by the Docker `nop` and `oracle` runs.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path

from factory import llm, prompts, sandbox

PROMPT_VERSION = "v1"
STAGE = "tests"
MAX_TOKENS = 24000
MAX_REPAIRS = 2
MIN_TESTS = 6
NOP_TIMEOUT = 120
TEST_FILE_NAME = "test_feature.py"

FORBIDDEN_MODULES = frozenset({
    "socket", "urllib", "requests", "httpx", "http", "aiohttp",
    "random", "subprocess", "multiprocessing", "ctypes",
})
FORBIDDEN_ATTRS = frozenset({
    ("time", "sleep"), ("datetime", "now"), ("datetime", "utcnow"),
    ("os", "system"), ("os", "popen"),
})
_ABS_PATH_RE = re.compile(r"^(?:[A-Za-z]:\\|/home/|/Users/|/root/|/tmp/)")


class TestsError(Exception):
    """The model's reply could not be turned into Python test code at all."""


@dataclass
class NopCheckResult:
    ran: bool = False
    collected: list[str] = field(default_factory=list)
    failed_on_nop: list[str] = field(default_factory=list)
    passed_on_nop: list[str] = field(default_factory=list)
    errors_on_nop: list[str] = field(default_factory=list)
    skipped_on_nop: list[str] = field(default_factory=list)
    collection_error: str = ""

    @property
    def ok(self) -> bool:
        if not self.ran:
            return True
        return (
            not self.collection_error
            and len(self.collected) >= MIN_TESTS
            and not self.passed_on_nop
            and not self.errors_on_nop
            and not self.skipped_on_nop
        )

    def problems(self) -> list[str]:
        if not self.ran:
            return []
        out: list[str] = []
        if self.collection_error:
            out.append(f"pytest collection failed on unpatched click: {self.collection_error}")
        elif len(self.collected) < MIN_TESTS:
            out.append(f"collected {len(self.collected)} test(s), need at least {MIN_TESTS}")
        if self.passed_on_nop:
            out.append(
                "these tests ALREADY PASS on unpatched click (would break nop=0.0): "
                + ", ".join(self.passed_on_nop[:8])
            )
        if self.errors_on_nop:
            out.append("these tests errored in setup/fixture: " + ", ".join(self.errors_on_nop[:8]))
        if self.skipped_on_nop:
            out.append("these tests were skipped (tests must not skip): " + ", ".join(self.skipped_on_nop[:8]))
        return out


@dataclass
class TestsResult:
    task_id: str
    model: str
    attempts: int
    code: str
    test_names: list[str]
    fail_to_pass: list[str]
    lint_errors: list[str]
    nop: NopCheckResult
    instruction_sha256: str
    public_api_sha256: str
    history: list[list[str]] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.lint_errors and self.nop.ok and bool(self.code.strip())


# ----------------------------------------------------------------------------- blind prompt inputs

def _sig(entry: str | dict) -> str:
    """repo_map lists methods as strings but functions as {"signature": ..., "doc": ...}: accept both."""
    return entry.get("signature", "") if isinstance(entry, dict) else str(entry)


def _public_signature_name(sig: str | dict) -> str:
    return _sig(sig).split("(", 1)[0].strip()


def public_api_summary(repo_map: dict) -> str:
    """Extract only public API names, param_types, decorators, and public signatures from repo_map."""
    public_classes: list[dict] = []
    public_functions: list[str] = []
    for mod in repo_map.get("modules", []):
        for cls in mod.get("classes", []):
            cname = cls.get("name", "")
            if not cname or cname.startswith("_"):
                continue
            methods = [
                _sig(m) for m in cls.get("methods", [])
                if (_public_signature_name(m) == "__init__" or not _public_signature_name(m).startswith("_"))
            ]
            public_classes.append({"name": cname, "bases": cls.get("bases", []), "methods": methods})
        for fn in mod.get("functions", []):
            fname = _public_signature_name(fn)
            if fname and not fname.startswith("_"):
                public_functions.append(_sig(fn))

    summary = {
        "tag": repo_map.get("tag", ""),
        "public_api": sorted(repo_map.get("public_api", {}).keys()),
        "param_types": repo_map.get("param_types", []),
        "decorators": repo_map.get("decorators", []),
        "public_classes": public_classes,
        "public_functions": public_functions,
    }
    return json.dumps(summary, separators=(",", ":"), ensure_ascii=False)


def build_prompt(spec_text: str, repo_map: dict) -> tuple[str, str, str]:
    """Return (prompt, instruction_sha256, public_api_sha256). Strictly blind: no solution/context/facts."""
    spec = spec_text.strip()
    pub = public_api_summary(repo_map)
    prompt = prompts.render(prompts.load("tests", PROMPT_VERSION), public_api=pub, spec=spec)
    return (
        prompt,
        hashlib.sha256(spec.encode("utf-8")).hexdigest(),
        hashlib.sha256(pub.encode("utf-8")).hexdigest(),
    )


# ----------------------------------------------------------------------------- extraction and static lint

def extract_python(reply: str) -> str:
    """Unwrap one fenced python block (or use raw reply if already Python)."""
    text = reply.strip()
    if not text:
        raise TestsError("empty model reply")
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", text, re.DOTALL)
    code = (m.group(1) if m else text).strip()
    if not code:
        raise TestsError("empty python block in model reply")
    return code + "\n"


def _has_assertion(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in {"raises", "warns"} or node.func.attr.startswith("assert"):
                return True
    return False


def lint_tests(code: str) -> tuple[list[str], list[str]]:
    """Static AST checks (no LLM). Returns (test_names, errors)."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [], [f"syntax error on line {e.lineno}: {e.msg}"]

    errors: list[str] = []
    test_names: list[str] = []
    seen_names: set[str] = set()
    imports_click = False

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            if node.name in seen_names:
                errors.append(f"duplicate test function name {node.name!r}")
            seen_names.add(node.name)
            test_names.append(node.name)
            if not _has_assertion(node):
                errors.append(f"test {node.name!r} has no assert or pytest.raises check")

    if len(test_names) < MIN_TESTS:
        errors.append(f"found {len(test_names)} top-level test_* functions, need at least {MIN_TESTS}")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".", 1)[0]
                if root == "click":
                    imports_click = True
                if alias.name.startswith("click._"):
                    errors.append(f"importing private click module {alias.name!r} is forbidden (blind spec-only rule)")
                if root in FORBIDDEN_MODULES:
                    errors.append(f"forbidden import {alias.name!r} (tests must be deterministic and offline)")
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".", 1)[0]
            if root == "click":
                imports_click = True
            if node.module.startswith("click._"):
                errors.append(f"importing from private module {node.module!r} is forbidden (blind spec-only rule)")
            if root in FORBIDDEN_MODULES:
                errors.append(f"forbidden import from {node.module!r} (tests must be deterministic and offline)")
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            pair = (node.value.id, node.attr)
            if pair in FORBIDDEN_ATTRS:
                errors.append(f"forbidden call {node.value.id}.{node.attr} (no sleep/wall-clock/shell)")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if _ABS_PATH_RE.match(node.value):
                errors.append(f"hardcoded local path literal {node.value!r} is forbidden; use tmp_path")

    if not imports_click:
        errors.append("test file must import click")

    return test_names, errors


# ----------------------------------------------------------------------------- local nop pre-check

def _parse_junit(xml_path: Path) -> tuple[list[str], list[str], list[str], list[str], list[str]]:
    """Return (collected, failed, passed, errored, skipped) node IDs from pytest junitxml."""
    root = ET.parse(xml_path).getroot()
    collected: list[str] = []
    failed: list[str] = []
    passed: list[str] = []
    errored: list[str] = []
    skipped: list[str] = []
    for case in root.iter("testcase"):
        name = case.attrib.get("name", "")
        node_id = f"tests/{TEST_FILE_NAME}::{name}"
        collected.append(node_id)
        if case.find("error") is not None:
            errored.append(node_id)
        elif case.find("skipped") is not None:
            skipped.append(node_id)
        elif case.find("failure") is not None:
            failed.append(node_id)
        else:
            passed.append(node_id)
    return collected, failed, passed, errored, skipped


def nop_check(repo: Path, code: str) -> NopCheckResult:
    """Run generated tests in a temp folder against the UNPATCHED click clone (still 100% blind)."""
    res = NopCheckResult(ran=True)
    with tempfile.TemporaryDirectory(prefix="factory-tests-nop-") as tmp:
        tdir = Path(tmp) / "tests"
        tdir.mkdir(parents=True, exist_ok=True)
        tfile = tdir / TEST_FILE_NAME
        tfile.write_text(code, encoding="utf-8", newline="\n")
        xml_path = Path(tmp) / "junit.xml"
        env = {
            **os.environ,
            "PYTHONPATH": str(Path(repo).resolve() / "src"),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "PYTHONHASHSEED": "0",  # stable output -> stable repair prompts (replay keys)
        }
        try:
            r = sandbox.run(
                [sys.executable, "-m", "pytest", f"tests/{TEST_FILE_NAME}", "-q",
                 "-p", "no:cacheprovider", f"--junitxml={xml_path}"],
                cwd=Path(tmp), env=env, timeout=NOP_TIMEOUT, readonly=(Path(repo) / "src",),
            )
        except subprocess.TimeoutExpired:
            res.collection_error = f"timed out after {NOP_TIMEOUT}s"
            return res

        if not xml_path.is_file():
            detail = (r.stderr or r.stdout).strip()[-600:]
            res.collection_error = detail or f"pytest exited {r.returncode} without junitxml"
            return res

        collected, failed, passed, errored, skipped = _parse_junit(xml_path)
        res.collected = collected
        res.failed_on_nop = failed
        res.passed_on_nop = passed
        res.errors_on_nop = errored
        res.skipped_on_nop = skipped
        if not collected:
            detail = (r.stdout or r.stderr).strip()[-600:]
            res.collection_error = detail or "0 tests collected"
    return res


# ----------------------------------------------------------------------------- stage

def write_tests(task_id: str, spec_text: str, repo_map: dict, *, repo: Path | None = None,
                model: str | None = None, check_nop: bool = True) -> TestsResult:
    """Paid unless cached. Up to 1 + MAX_REPAIRS model calls. Strictly blind to solution.patch."""
    if check_nop and repo is None:
        raise ValueError("repo is required when check_nop=True")
    model = model or llm.model_for(STAGE)
    system = prompts.load("system", "v1")
    prompt, spec_sha, pub_sha = build_prompt(spec_text, repo_map)

    history: list[list[str]] = []
    attempt_prompt = prompt
    code = ""
    test_names: list[str] = []
    lint_errors: list[str] = []
    nop = NopCheckResult(ran=False)

    for attempt in range(1, MAX_REPAIRS + 2):
        reply = llm.call(attempt_prompt, model=model, stage=STAGE, system=system,
                         temperature=0.0, max_tokens=MAX_TOKENS)
        try:
            code = extract_python(reply)
            test_names, lint_errors = lint_tests(code)
        except TestsError as e:
            code, test_names, lint_errors = "", [], [str(e)]

        if not lint_errors and check_nop and repo is not None:
            nop = nop_check(repo, code)
        else:
            nop = NopCheckResult(ran=False)

        problems = list(lint_errors) + nop.problems()
        history.append(problems)
        if not problems and code.strip():
            f2p = nop.collected if nop.collected else [f"tests/{TEST_FILE_NAME}::{n}" for n in test_names]
            return TestsResult(
                task_id=task_id, model=model, attempts=attempt, code=code, test_names=test_names,
                fail_to_pass=f2p, lint_errors=lint_errors, nop=nop,
                instruction_sha256=spec_sha, public_api_sha256=pub_sha, history=history,
            )
        if attempt > MAX_REPAIRS:
            break
        attempt_prompt = (
            prompt
            + "\n\n# Your previous attempt\n\n"
            + reply.strip()
            + "\n\n# Problems found\n\nFix every problem below and reply with the complete fenced Python file:\n"
            + "\n".join(f"- {llm.stable_text(p)}" for p in problems)
        )

    f2p = nop.collected if nop.collected else [f"tests/{TEST_FILE_NAME}::{n}" for n in test_names]
    return TestsResult(
        task_id=task_id, model=model, attempts=len(history), code=code, test_names=test_names,
        fail_to_pass=f2p, lint_errors=lint_errors, nop=nop,
        instruction_sha256=spec_sha, public_api_sha256=pub_sha, history=history,
    )


def write_files(result: TestsResult, cand_dir: Path, *, force: bool = False) -> Path:
    """Write candidates/<id>/tests/test_feature.py (or .rejected.py), fail_to_pass.json, and tests_report.json."""
    out = Path(cand_dir) / "tests"
    out.mkdir(parents=True, exist_ok=True)
    target = out / (TEST_FILE_NAME if result.passed else "test_feature.rejected.py")
    if result.passed and target.exists() and not force:
        raise FileExistsError(f"{target} already exists (use force to replace it)")
    target.write_text(result.code, encoding="utf-8", newline="\n")
    if result.passed:
        (out / "test_feature.rejected.py").unlink(missing_ok=True)
        (out / "fail_to_pass.json").write_text(
            json.dumps(result.fail_to_pass, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    report = {
        "task_id": result.task_id,
        "prompt_version": PROMPT_VERSION,
        "model": result.model,
        "attempts": result.attempts,
        "passed": result.passed,
        "blind_wall": {
            "inputs": ["instruction.md", "repo_map.public_api_summary"],
            "excluded": ["solution.patch", "context.md", "facts.md", "feature.json:files_touched"],
            "instruction_sha256": result.instruction_sha256,
            "public_api_sha256": result.public_api_sha256,
        },
        "test_names": result.test_names,
        "fail_to_pass_count": len(result.fail_to_pass),
        "lint_errors": result.lint_errors,
        "nop_check": asdict(result.nop),
        "problems_per_attempt": result.history,
        "note": "blind pre-check against unpatched click only; Docker nop/oracle decides final validity",
    }
    (out / "tests_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    return target
